# Company Memory AI

Institutional memory for engineering teams. Ask *why* your team made any engineering decision — get answers sourced directly from your PR history.

## Quickstart (4 steps)

```bash
# 1. Install
pip install -r requirements.txt

# 2. Set keys
export ANTHROPIC_API_KEY=sk-ant-...
export GITHUB_TOKEN=ghp_...       # optional, but avoids rate limits

# 3. Ingest a repo's PR history
python -m src.pipeline.ingest --owner <org> --repo <repo> --max-prs 200

# 4. Ask questions
python -m src.pipeline.query "Why do we use feature flags instead of direct deploys?"

# Or run the web UI
python app.py
# → open http://localhost:5000
```

## Architecture

```
GitHub PRs + comments
        ↓
  src/ingester/github.py    ← fetch PRs, review comments, issue comments
        ↓
  src/pipeline/ingest.py    ← chunk (sliding window) → embed → store
        ↓
  src/retriever/vector_store.py  ← FAISS IndexFlatL2, persisted to data/processed/
        ↓
  src/pipeline/query.py     ← embed query → retrieve top-k → Claude (RAG)
        ↓
  app.py                    ← Flask API + minimal web UI
```

## Config

Tweak constants at the top of each file:

| File | Constant | Default |
|------|----------|---------|
| `src/pipeline/ingest.py` | `CHUNK_SIZE` | 512 chars |
| `src/pipeline/ingest.py` | `CHUNK_OVERLAP` | 64 chars |
| `src/pipeline/query.py` | `TOP_K` | 5 |
| `src/pipeline/query.py` | `CLAUDE_MODEL` | claude-sonnet-4-6 |
| `src/embedder/local.py` | `DEFAULT_MODEL` | all-MiniLM-L6-v2 |

## Week-by-week MVP plan

- **Week 1** — Ingest one real repo. Verify chunks make sense.
- **Week 2** — Wire query.py end-to-end. Get first real answer with citations.
- **Week 3** — Run `app.py`. Record a Loom demo.
- **Week 4** — Send the Loom to 10 engineering managers. Book discovery calls.

## What's not built yet (intentionally)

- Multi-tenant / auth
- Jira / Confluence ingestion (next after GitHub is validated)
- Streaming responses
- Metadata filtering
- Accounts / billing
