"""Pluggable LLM client supporting Gemini, Groq, OpenAI, and Ollama."""

from __future__ import annotations

import json
import os
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path

import httpx

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def load_dotenv(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from a .env file into os.environ if unset."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def extract_json_object(raw_text: str) -> dict:
    """Extract and parse a JSON object from raw LLM output."""
    text = raw_text.strip()
    match = _JSON_BLOCK_RE.search(text)
    if match:
        text = match.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


class LLMClient(ABC):
    """Abstract interface for text-generation models."""

    provider_name: str
    model_name: str

    @abstractmethod
    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Send prompts and return a parsed JSON dictionary."""


class GeminiLLMClient(LLMClient):
    """Google Gemini backend using the `google-genai` SDK."""

    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash-lite") -> None:
        from google import genai
        from google.genai import types

        self.provider_name = "gemini"
        self.model_name = model_name
        self._client = genai.Client(api_key=api_key)
        self._types = types

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        config = self._types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.0,
            response_mime_type="application/json",
        )
        for attempt in range(5):
            try:
                response = self._client.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=config,
                )
                return extract_json_object(response.text or "")
            except Exception as exc:
                if attempt == 4:
                    raise
                msg = str(exc).lower()
                delay = 15.0 * (attempt + 1) if ("429" in msg or "quota" in msg or "rate" in msg) else 2.0 * (attempt + 1)
                time.sleep(delay)
        raise RuntimeError("Unreachable")


class OpenAICompatibleClient(LLMClient):
    """OpenAI-compatible Chat Completions client (Groq, OpenAI, Ollama)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model_name: str,
        provider_name: str = "openai-compatible",
        timeout: float = 30.0,
    ) -> None:
        self.provider_name = provider_name
        self.model_name = model_name
        self._endpoint = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._timeout = timeout

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "model": self.model_name,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        for attempt in range(3):
            try:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(self._endpoint, headers=headers, json=payload)
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"]
                    return extract_json_object(content)
            except httpx.HTTPError:
                if attempt == 2:
                    raise
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError("Unreachable")


def create_llm_client(
    provider: str | None = None,
    model: str | None = None,
    env_file: Path | None = None,
) -> LLMClient:
    """Create an LLM client from explicit args or environment variables."""
    if env_file is not None:
        load_dotenv(env_file)

    chosen = (provider or os.getenv("LLM_PROVIDER") or "").strip().lower()

    if not chosen:
        if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
            chosen = "gemini"
        elif os.getenv("GROQ_API_KEY"):
            chosen = "groq"
        elif os.getenv("OPENAI_API_KEY"):
            chosen = "openai"
        elif os.getenv("OLLAMA_MODEL"):
            chosen = "ollama"

    if chosen == "gemini":
        key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise EnvironmentError("Missing GEMINI_API_KEY (or GOOGLE_API_KEY).")
        return GeminiLLMClient(key, model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))

    if chosen == "groq":
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise EnvironmentError("Missing GROQ_API_KEY.")
        return OpenAICompatibleClient(
            base_url="https://api.groq.com/openai/v1",
            api_key=key,
            model_name=model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            provider_name="groq",
        )

    if chosen == "openai":
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise EnvironmentError("Missing OPENAI_API_KEY.")
        return OpenAICompatibleClient(
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            api_key=key,
            model_name=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            provider_name="openai",
        )

    if chosen == "ollama":
        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        return OpenAICompatibleClient(
            base_url=base,
            api_key="ollama",
            model_name=model or os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
            provider_name="ollama",
            timeout=60.0,
        )

    raise EnvironmentError(
        "No LLM provider configured. Set GEMINI_API_KEY, GROQ_API_KEY, "
        "OPENAI_API_KEY, or OLLAMA_MODEL in .env or environment variables."
    )
