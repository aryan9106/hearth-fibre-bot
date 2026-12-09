(() => {
  const articlesMap = new Map();
  let allArticles = [];
  let currentReport = { summary: null, results: [] };

  // Tab switching
  document.querySelectorAll('.tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((b) => b.classList.remove('active'));
      document.querySelectorAll('.panel').forEach((p) => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    });
  });

  function badgeInfo(decision) {
    if (decision === 'answered') return ['Answered', 'badge-answered'];
    if (decision === 'refused_policy') return ['Policy Refusal', 'badge-refused'];
    return ['Could Not Answer', 'badge-cannot'];
  }

  function showArticleInDrawer(articleId) {
    const art = articlesMap.get(articleId);
    const body = document.getElementById('drawer-body');
    if (!art) {
      body.innerHTML = `<p class="muted">Article ${articleId} not found.</p>`;
      return;
    }
    const status = art.is_outdated
      ? `<span class="badge badge-cannot">Outdated → ${art.superseded_by}</span>`
      : `<span class="badge badge-answered">Active</span>`;
    body.innerHTML = `
      <div class="msg-meta" style="margin-bottom:8px;">
        <strong>${art.article_id}: ${art.title}</strong>
        ${status}
      </div>
      <div class="muted" style="margin-bottom:10px;">Last updated: ${art.last_updated}</div>
      <div style="white-space:pre-wrap;">${escapeHtml(art.body)}</div>
    `;
  }

  function escapeHtml(text) {
    return text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function appendMessage(role, text, meta = null) {
    const box = document.getElementById('chat-messages');
    const div = document.createElement('div');
    div.className = `msg ${role}`;
    if (meta) {
      const [label, cls] = badgeInfo(meta.decision);
      const citeBtns = (meta.citations || [])
        .map((c) => `<button type="button" class="cite-btn" data-cite="${c}">${c}</button>`)
        .join('');
      div.innerHTML = `
        <div class="msg-meta">
          <span class="badge ${cls}">${label}</span>
          ${citeBtns}
        </div>
        <p>${escapeHtml(text)}</p>
      `;
      div.querySelectorAll('.cite-btn').forEach((b) => {
        b.addEventListener('click', () => showArticleInDrawer(b.dataset.cite));
      });
    } else {
      div.innerHTML = `<p>${escapeHtml(text)}</p>`;
    }
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  async function askQuestion(question) {
    const input = document.getElementById('chat-input');
    const btn = document.getElementById('send-btn');
    appendMessage('user', question);
    input.value = '';
    btn.disabled = true;

    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      if (!res.ok) {
        appendMessage('bot', data.error || 'Request failed.', { decision: 'cannot_answer', citations: [] });
      } else {
        appendMessage('bot', data.answer, data);
        if (data.citations && data.citations.length > 0) {
          showArticleInDrawer(data.citations[0]);
        }
      }
    } catch (err) {
      appendMessage('bot', `Network error: ${err.message}`, { decision: 'cannot_answer', citations: [] });
    } finally {
      btn.disabled = false;
    }
  }

  document.getElementById('chat-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = document.getElementById('chat-input').value.trim();
    if (q) askQuestion(q);
  });

  document.querySelectorAll('.chip').forEach((chip) => {
    chip.addEventListener('click', () => askQuestion(chip.dataset.q));
  });

  function renderArticles() {
    const q = document.getElementById('article-search').value.trim().toLowerCase();
    const hideOutdated = document.getElementById('hide-outdated').checked;
    const grid = document.getElementById('articles-grid');

    const filtered = allArticles.filter((a) => {
      if (hideOutdated && a.is_outdated) return false;
      if (!q) return true;
      return (
        a.article_id.toLowerCase().includes(q) ||
        a.title.toLowerCase().includes(q) ||
        a.body.toLowerCase().includes(q)
      );
    });

    grid.innerHTML = filtered
      .map((a) => {
        const badge = a.is_outdated
          ? `<span class="badge badge-cannot">Outdated → ${a.superseded_by}</span>`
          : `<span class="badge badge-answered">Active</span>`;
        return `
          <div class="card ${a.is_outdated ? 'outdated' : ''}">
            <div class="card-head">
              <strong>${a.article_id}: ${escapeHtml(a.title)}</strong>
              ${badge}
            </div>
            <div class="muted">Updated: ${a.last_updated}</div>
            ${a.supersede_reason ? `<div class="muted">${escapeHtml(a.supersede_reason)}</div>` : ''}
            <div class="card-body">${escapeHtml(a.body)}</div>
          </div>
        `;
      })
      .join('');
  }

  function renderReport() {
    const { summary, results } = currentReport;
    document.getElementById('kpi-total').textContent = summary ? summary.total_questions : '—';
    document.getElementById('kpi-answered').textContent = summary ? summary.answered_count : '—';
    document.getElementById('kpi-unanswered').textContent = summary ? summary.could_not_answer_count : '—';
    document.getElementById('kpi-refused').textContent = summary ? summary.policy_refusal_count : '—';

    const filter = document.getElementById('report-filter').value;
    const list = document.getElementById('report-list');
    if (!results || results.length === 0) {
      list.innerHTML = '<p class="muted">No batch results loaded yet. Run <code>python main.py</code> or click "Run 60-Question Batch".</p>';
      return;
    }

    const filtered = results.filter((r) => filter === 'all' || r.decision === filter);
    list.innerHTML = filtered
      .map((r) => {
        const [label, cls] = badgeInfo(r.decision);
        const cites = (r.citations && r.citations.length) ? r.citations.join(', ') : 'None';
        return `
          <div class="card">
            <div class="card-head">
              <strong>${r.question_id}: ${escapeHtml(r.question)}</strong>
              <span class="badge ${cls}">${label}</span>
            </div>
            <div class="muted">Citations: ${cites}</div>
            <div class="card-body">${escapeHtml(r.answer)}</div>
          </div>
        `;
      })
      .join('');
  }

  document.getElementById('article-search').addEventListener('input', renderArticles);
  document.getElementById('hide-outdated').addEventListener('change', renderArticles);
  document.getElementById('report-filter').addEventListener('change', renderReport);

  document.getElementById('run-batch-btn').addEventListener('click', async () => {
    const btn = document.getElementById('run-batch-btn');
    btn.disabled = true;
    btn.textContent = 'Running 60 questions...';
    try {
      const res = await fetch('/api/run-batch', { method: 'POST' });
      const data = await res.json();
      if (!res.ok) {
        alert(data.error || 'Batch run failed.');
      } else {
        currentReport = data;
        renderReport();
      }
    } finally {
      btn.disabled = false;
      btn.textContent = 'Run 60-Question Batch';
    }
  });

  async function init() {
    const [artsRes, repRes] = await Promise.all([fetch('/api/articles'), fetch('/api/report')]);
    allArticles = await artsRes.json();
    allArticles.forEach((a) => articlesMap.set(a.article_id, a));
    renderArticles();
    currentReport = await repRes.json();
    renderReport();
  }

  init();
})();
