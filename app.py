"""
Company Memory AI — minimal Flask web UI.

Single endpoint, single page. This is the demo layer.

Run:
    ANTHROPIC_API_KEY=sk-... python app.py

Then open http://localhost:5000
"""

from __future__ import annotations
import os
from flask import Flask, request, jsonify, render_template_string
from src.pipeline.query import query as run_query

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Company Memory AI</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: #0a0c0f; color: #e8eaf0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      min-height: 100vh; display: flex; flex-direction: column; align-items: center;
      padding: 60px 24px;
    }
    h1 { font-size: 1.5rem; font-weight: 800; margin-bottom: 8px; letter-spacing: -0.02em; }
    h1 span { color: #4f7cff; }
    .sub { color: #6b7280; font-size: 0.9rem; margin-bottom: 40px; }
    .box {
      width: 100%; max-width: 700px;
      background: #111318; border: 1px solid #1e2229; border-radius: 12px; padding: 28px;
    }
    textarea {
      width: 100%; background: #0a0c0f; border: 1px solid #1e2229; border-radius: 8px;
      padding: 14px; color: #e8eaf0; font-size: 0.95rem; resize: vertical;
      min-height: 80px; outline: none; font-family: inherit;
    }
    textarea:focus { border-color: #4f7cff; }
    button {
      margin-top: 12px; background: #4f7cff; color: #fff; border: none;
      border-radius: 8px; padding: 12px 24px; font-size: 0.95rem; font-weight: 700;
      cursor: pointer; transition: opacity 0.15s;
    }
    button:hover { opacity: 0.85; }
    button:disabled { opacity: 0.5; cursor: not-allowed; }
    #result { margin-top: 28px; display: none; }
    .answer-label {
      font-size: 0.7rem; font-weight: 700; letter-spacing: 0.1em;
      text-transform: uppercase; color: #34d399; margin-bottom: 12px;
    }
    .answer-text {
      font-size: 0.9rem; color: #9ca3af; line-height: 1.75;
      white-space: pre-wrap; margin-bottom: 20px;
    }
    .sources-label {
      font-size: 0.7rem; font-weight: 700; letter-spacing: 0.1em;
      text-transform: uppercase; color: #6b7280; margin-bottom: 10px;
    }
    .source-chip {
      display: inline-flex; align-items: center; gap: 6px;
      background: #1a1f2e; border: 1px solid #2a3d7a; color: #4f7cff;
      font-size: 0.75rem; padding: 5px 12px; border-radius: 4px;
      margin: 4px 4px 0 0; text-decoration: none;
    }
    .source-chip:hover { border-color: #4f7cff; }
    .error { color: #f87171; font-size: 0.875rem; margin-top: 12px; }
  </style>
</head>
<body>
  <h1>Company<span>Memory</span> AI</h1>
  <p class="sub">Ask why your team made any engineering decision.</p>

  <div class="box">
    <textarea id="q" placeholder="Why do we use feature flags instead of direct deploys?&#10;&#10;Why is the auth service a separate microservice?&#10;&#10;Why do we use gRPC instead of REST for internal APIs?"></textarea>
    <button id="ask-btn" onclick="ask()">Ask</button>

    <div id="result">
      <div class="answer-label">Answer — sourced from your PR history</div>
      <div class="answer-text" id="answer"></div>
      <div class="sources-label">Sources</div>
      <div id="sources"></div>
    </div>
    <div class="error" id="error" style="display:none"></div>
  </div>

  <script>
    async function ask() {
      const q = document.getElementById('q').value.trim();
      if (!q) return;
      const btn = document.getElementById('ask-btn');
      btn.disabled = true;
      btn.textContent = 'Thinking…';
      document.getElementById('result').style.display = 'none';
      document.getElementById('error').style.display = 'none';

      try {
        const res = await fetch('/query', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({question: q})
        });
        const data = await res.json();
        if (data.error) throw new Error(data.error);

        document.getElementById('answer').textContent = data.answer;

        const sourcesEl = document.getElementById('sources');
        sourcesEl.innerHTML = '';
        (data.sources || []).forEach(s => {
          const a = document.createElement('a');
          a.className = 'source-chip';
          a.href = s.pr_url || '#';
          a.target = '_blank';
          a.textContent = `PR #${s.pr_number} (${s.type})`;
          sourcesEl.appendChild(a);
        });

        document.getElementById('result').style.display = 'block';
      } catch (err) {
        document.getElementById('error').textContent = err.message;
        document.getElementById('error').style.display = 'block';
      } finally {
        btn.disabled = false;
        btn.textContent = 'Ask';
      }
    }

    document.getElementById('q').addEventListener('keydown', e => {
      if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) ask();
    });
  </script>
</body>
</html>
"""


@app.get("/")
def index():
    return render_template_string(HTML)


@app.post("/query")
def query_endpoint():
    body = request.get_json(force=True)
    question = (body.get("question") or "").strip()
    if not question:
        return jsonify({"error": "question is required"}), 400
    try:
        result = run_query(question)
        return jsonify(result)
    except FileNotFoundError:
        return jsonify({"error": "No index found. Run `python -m src.pipeline.ingest` first."}), 503
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(debug=True, port=port)
