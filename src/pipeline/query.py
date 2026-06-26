"""
Query pipeline.

Retrieves relevant chunks from the FAISS index, builds an augmented prompt,
and calls Claude to generate an answer grounded in real PR history.

Usage:
    python -m src.pipeline.query "Why do we use feature flags instead of direct deploys?"
"""

from __future__ import annotations
import os
import sys
import anthropic
from src.embedder.local import LocalEmbedder
from src.retriever.vector_store import VectorStore

TOP_K = 5
CLAUDE_MODEL = "claude-sonnet-4-6"


SYSTEM_PROMPT = """\
You are Company Memory AI — an institutional knowledge assistant for an engineering team.

You answer questions about engineering decisions, conventions, and the reasoning behind \
architectural choices. Your answers are grounded exclusively in the PR history, review \
comments, and design docs provided to you as context.

Rules:
- Only answer based on the provided context. If the context doesn't contain enough \
  information to answer confidently, say so honestly — do not speculate.
- Cite your sources. After your answer, list the PR numbers or document IDs you drew from.
- Be direct. Engineers want the reasoning, not padding.
- Format: 2–4 sentences of answer, then a "Sources:" line.
"""


def build_context(chunks: list[dict]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        meta = chunk.get("metadata", {})
        pr_num = meta.get("pr_number", "?")
        pr_url = meta.get("pr_url", "")
        author = meta.get("author", "unknown")
        doc_type = meta.get("type", "unknown")
        header = f"[{i}] PR #{pr_num} ({doc_type}) by @{author}"
        if pr_url:
            header += f" — {pr_url}"
        parts.append(f"{header}\n{chunk['text']}")
    return "\n\n---\n\n".join(parts)


def query(question: str, top_k: int = TOP_K) -> dict:
    """
    Run a full RAG query.

    Args:
        question: Plain-English question from a new hire.
        top_k:    Number of chunks to retrieve.

    Returns:
        dict with keys: answer (str), sources (list[dict])
    """
    # Load index
    store = VectorStore()
    store.load()

    # Embed the question and retrieve
    embedder = LocalEmbedder()
    q_vec = embedder.embed_query(question)
    chunks = store.search(q_vec, top_k=top_k)

    if not chunks:
        return {"answer": "No relevant context found in the indexed PR history.", "sources": []}

    # Build augmented prompt
    context = build_context(chunks)
    user_message = f"Context from PR history:\n\n{context}\n\n---\n\nQuestion: {question}"

    # Call Claude
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    answer = response.content[0].text

    sources = [
        {
            "pr_number": c["metadata"].get("pr_number"),
            "pr_url": c["metadata"].get("pr_url", ""),
            "type": c["metadata"].get("type", ""),
            "score": c.get("score"),
        }
        for c in chunks
    ]

    return {"answer": answer, "sources": sources}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m src.pipeline.query '<question>'")
        sys.exit(1)

    question = " ".join(sys.argv[1:])
    print(f"\nQuestion: {question}\n")
    result = query(question)
    print(result["answer"])
    print("\nSources:")
    for s in result["sources"]:
        print(f"  PR #{s['pr_number']} ({s['type']}) — {s['pr_url']}")
