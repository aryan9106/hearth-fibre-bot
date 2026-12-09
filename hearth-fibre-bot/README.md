# 🔥 Hearth Fibre – AI-Powered Help Centre Answer Bot

**An intelligent, retrieval-augmented customer support system that delivers accurate, source-grounded answers using a knowledge base of 40 official help centre articles.**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)
![AI](https://img.shields.io/badge/AI-Gemini%20%7C%20LLM-orange)
![RAG](https://img.shields.io/badge/Architecture-RAG-green)
![Flask](https://img.shields.io/badge/Web%20Framework-Flask-black?logo=flask)
![Status](https://img.shields.io/badge/Project-Completed-success)

---

## 📌 Project Overview

**Hearth Fibre Help Centre Answer Bot** is an AI-powered customer support application designed to answer customer queries using only the information available in 40 official Hearth Fibre help centre articles (`A01.md`–`A40.md`).

The system uses a **Retrieval-Augmented Generation (RAG)** approach combined with hybrid search, article freshness detection, and response verification to provide reliable and trustworthy answers.

Unlike traditional AI chatbots, this system does not generate answers based on general knowledge. Every response must be supported by relevant knowledge base articles.

If the required information is unavailable, the bot explicitly responds with **"I don't know"** rather than generating misleading information.

### 🎯 Key Objectives

- Provide accurate and context-aware customer support.
- Generate answers strictly from approved knowledge base articles.
- Cite the source article used for every answer.
- Detect and exclude outdated or superseded articles.
- Prevent unauthorized promises, policy violations, and prompt injection attacks.
- Identify unsupported questions and respond with safe abstentions.
- Evaluate chatbot performance using a 60-question evaluation dataset.

---

## ✨ Key Features

### 1. Retrieval-Augmented Generation (RAG)
- Retrieves relevant information before generating an answer.
- Combines BM25 keyword search with dense semantic retrieval.
- Uses article titles with higher retrieval importance.
- Supports cross-reference expansion for related support topics.

### 2. Knowledge Base Freshness Detection
- Automatically extracts article IDs and last-updated dates.
- Detects potentially outdated articles using TF-IDF similarity.
- Compares article update dates to identify superseded content.
- Excludes outdated versions from the active retrieval index.

### 3. Grounded Answer Generation
- Generates answers using retrieved knowledge base content only.
- Provides article-level citations for traceability.
- Uses structured JSON responses.
- Supports three response decisions:
  - `answered`
  - `cannot_answer`
  - `refused_policy`

### 4. Response Verification and Safety
- Validates all cited article IDs.
- Checks whether answers contain unsupported claims.
- Blocks unauthorized refunds, fee waivers, and service guarantees.
- Detects attempts to manipulate the chatbot through prompt injection.
- Uses safe escalation responses when required.

### 5. Interactive Web Application
- Flask-based chatbot interface.
- Interactive customer question-and-answer experience.
- Clickable article citations.
- Knowledge base browser.
- Batch evaluation report viewer.

### 6. Automated Evaluation
- Evaluates the system against 60 predefined questions.
- Displays answers, decisions, and citations.
- Counts successfully answered and unanswered questions.
- Exports evaluation results in JSON and Markdown formats.

---

## 🏗️ System Architecture

The project follows a modular architecture that separates knowledge ingestion, retrieval, answer generation, verification, and application delivery.

```mermaid
flowchart TD
    A[Customer Query] --> B[Query Processing]
    B --> C[Hybrid Retrieval]
    C --> D[BM25 Keyword Search]
    C --> E[Dense Semantic Search]
    D --> F[Relevant Articles]
    E --> F
    F --> G[Context Preparation]
    G --> H[LLM Answer Generation]
    H --> I[Response Verifier]
    I --> J{Validation Result}
    J -->|Valid| K[Grounded Answer + Citations]
    J -->|Invalid| L[Safe Abstention / Escalation]
    K --> M[Customer]
    L --> M
```

### Architecture Components

| Component | Responsibility |
|---|---|
| Loader | Loads and parses the 40 Markdown articles and evaluation questions. |
| Freshness Resolver | Identifies outdated and superseded articles. |
| Hybrid Retriever | Retrieves relevant documents using keyword and semantic search. |
| Grounded Bot | Generates answers using retrieved knowledge. |
| Response Verifier | Validates citations and checks policy violations. |
| Batch Runner | Executes the evaluation dataset and generates reports. |
| Flask Web UI | Provides an interactive chatbot and knowledge base interface. |

---

## 📂 Project Structure

```text
hearth-fibre-bot/
│
├── articles/
│   ├── A01.md
│   ├── A02.md
│   ├── ...
│   └── A40.md
│
├── src/
│   ├── loader.py
│   ├── freshness.py
│   ├── retriever.py
│   ├── bot.py
│   └── verifier.py
│
├── tests/
│   └── ...
│
├── results/
│   ├── answers.json
│   └── report.md
│
├── main.py
├── app.py
├── questions.csv
├── requirements.txt
├── .env.example
└── README.md
```

---

## ⚙️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Google Gemini API | AI-powered answer generation |
| Large Language Models (LLMs) | Natural language understanding and response generation |
| RAG | Grounded question answering |
| BM25 | Keyword-based document retrieval |
| TF-IDF | Article similarity and freshness detection |
| Semantic Embeddings | Meaning-based document retrieval |
| Flask | Web application framework |
| JSON | Structured response generation and evaluation |
| Markdown | Knowledge base article storage |
| Python Unittest | Unit and integration testing |

---

## 🔄 Working Methodology

The application follows these major processing stages:

**Step 1 – Knowledge Base Loading**

The loader reads all 40 Markdown articles and extracts their IDs, titles, last-updated dates, and content.

**Step 2 – Article Freshness Analysis**

The freshness resolver compares article similarity and modification dates to identify older versions that may have been superseded.

**Step 3 – Query Processing**

The customer's question is processed and expanded using domain-specific terminology to improve retrieval accuracy.

**Step 4 – Hybrid Information Retrieval**

The retriever combines BM25 keyword matching and dense semantic search to identify relevant articles. Related articles may also be included through one-hop cross-reference expansion.

**Step 5 – AI Answer Generation**

The retrieved content is passed to the configured language model, which generates a response using only the provided information.

**Step 6 – Response Verification**

The verifier checks citations, unsupported claims, response structure, and unauthorized promises.

**Step 7 – Final Response**

The customer receives a verified answer with source citations, a safe refusal, or an explicit "I don't know" response when information is unavailable.

---

## 🛡️ Safety and Reliability

Customer support systems must avoid providing incorrect information or making promises that are not authorized.

This project implements several safety mechanisms:

| Safety Mechanism | Description |
|---|---|
| Source Grounding | Answers must be based on retrieved articles. |
| Citation Validation | Only valid, active article citations are accepted. |
| Prompt Injection Protection | Attempts to override system instructions are rejected. |
| Policy Enforcement | Unauthorized refunds, fee waivers, and guarantees are blocked. |
| Outdated Content Filtering | Superseded articles are excluded from retrieval. |
| Safe Abstention | Unsupported questions receive an explicit refusal to guess. |
| Structured Output | Responses follow a predefined JSON schema. |

**Fallback Support Message:**

"I don't know. Let me connect you to support on 1800-200-4141."

---

## 🚀 Handling 30,000 Chats Per Day

The architecture includes a proposed scalability strategy for handling approximately 30,000 customer conversations per day.

The average request rate is approximately 0.35 queries per second, with estimated peak traffic of 2–3 queries per second.

The proposed optimization techniques include:

- **Semantic Caching:** Reuses previously verified answers for highly similar questions, targeting a similarity threshold of 0.94.
- **Hybrid Retrieval:** Combines keyword and semantic search to improve retrieval quality.
- **Asynchronous Processing:** Uses background workers to manage incoming requests.
- **Rate-Limit Management:** Implements provider backoff and failover strategies.
- **Automated Faithfulness Auditing:** Uses an LLM-as-a-Judge approach to evaluate sampled conversations.
- **Golden Dataset Testing:** Runs regression tests before deploying changes.
- **Monitoring:** Tracks unsupported answers, negative feedback, repeated queries, and human-agent escalations.

These are proposed production-scale optimizations and should be benchmarked under real workloads before claiming production capacity.

---

## 📋 Evaluation and Testing

The application includes a predefined dataset containing 60 customer support questions.

The evaluation process checks:

- Answer correctness.
- Citation accuracy.
- Knowledge base grounding.
- Correct abstention for unsupported questions.
- Detection of outdated information.
- Resistance to prompt injection.
- Prevention of unauthorized promises.
- Multi-article question handling.

### Run Evaluation

```bash
python main.py
```

The evaluation generates:

- `results/answers.json` – Structured answers and citations.
- `results/report.md` – Human-readable evaluation report.

### Run Tests

```bash
python -m unittest discover -s tests -v
```

### Run Knowledge Base Audit

```bash
python main.py --audit
```

---

## 💻 Installation and Setup

### Prerequisites

- Python 3.10 or higher.
- Git.
- Internet connection.
- API key from a supported LLM provider, if using a hosted model.

### Step 1 – Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
```

```bash
cd hearth-fibre-bot
```

### Step 2 – Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3 – Configure Environment Variables

Create a `.env` file using the example configuration:

**Windows:**

```bash
copy .env.example .env
```

Add your preferred provider API key to `.env`.

Example:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Other supported configuration options:

```env
GROQ_API_KEY=your_groq_api_key
OPENAI_API_KEY=your_openai_api_key
OLLAMA_MODEL=your_ollama_model
```

Use only one provider configuration at a time unless your application explicitly supports multiple providers.

**Important:** Never upload your `.env` file or expose API keys on GitHub.

### Step 4 – Run the Evaluation

```bash
python main.py
```

### Step 5 – Launch the Web Application

```bash
python app.py
```

Open your browser and navigate to:

```text
http://127.0.0.1:5050
```

### Step 6 – Run Interactive Terminal Chat

```bash
python main.py --chat
```

### Optional – Use Groq

```bash
python main.py --provider groq --model llama-3.3-70b-versatile
```

---

## 📊 Expected Project Outcomes

The system is designed to demonstrate:

- Reliable knowledge-grounded customer support.
- Improved retrieval through hybrid search.
- Automatic detection of outdated knowledge.
- Reduced hallucinations through answer verification.
- Safe handling of unsupported and adversarial queries.
- Automated evaluation and performance monitoring.
- A modular architecture that can be extended for production workloads.

---

## 🔮 Future Enhancements

Potential improvements for future versions include:

- Redis-based semantic caching.
- Vector database integration.
- Docker containerization.
- Cloud deployment using AWS or Google Cloud.
- Authentication and role-based access control.
- Conversation history and context management.
- Human-agent handoff integration.
- Real-time monitoring dashboard.
- Automated knowledge base updates.
- Advanced evaluation using NLI-based faithfulness scoring.

---

## 👨‍💻 Skills Demonstrated

This project demonstrates practical implementation and understanding of:

- Python Programming
- Artificial Intelligence
- Machine Learning Concepts
- Generative AI
- Retrieval-Augmented Generation (RAG)
- Natural Language Processing (NLP)
- Information Retrieval
- Semantic Search
- Prompt Engineering
- LLM Integration
- AI Safety and Hallucination Prevention
- Flask Web Development
- Software Testing
- System Architecture

---

## 📌 Project Information

| Field | Details |
|---|---|
| Project Name | Hearth Fibre – Help Centre Answer Bot |
| Project Type | AI/ML and Generative AI |
| Domain | Intelligent Customer Support |
| Primary Language | Python |
| AI Architecture | Retrieval-Augmented Generation (RAG) |
| Interface | Flask Web Application |
| Knowledge Base | 40 Help Centre Articles |
| Evaluation Dataset | 60 Questions |

---

## 📄 License

This project is intended for educational and portfolio demonstration purposes. Add a suitable open-source license if you intend to permit reuse or redistribution.

---

## ⭐ Support

If you find this project interesting, consider giving the repository a ⭐ on GitHub.

**Built with Python, Generative AI, and a focus on reliable AI-powered customer support.**