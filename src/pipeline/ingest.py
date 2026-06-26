"""
Ingestion pipeline.

Orchestrates: fetch PRs → chunk text → embed → store in FAISS → persist.

Usage:
    python -m src.pipeline.ingest --owner octocat --repo hello-world
"""

from __future__ import annotations
import argparse
import textwrap
from src.ingester.github import fetch_pr_documents, Document
from src.embedder.local import LocalEmbedder
from src.retriever.vector_store import VectorStore


CHUNK_SIZE = 512    # characters
CHUNK_OVERLAP = 64  # characters


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Sliding-window chunker. Step = chunk_size - overlap so context at
    boundaries appears in both neighbours.
    """
    if len(text) <= chunk_size:
        return [text]
    step = chunk_size - overlap
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start += step
    return chunks


def ingest(owner: str, repo: str, max_prs: int = 200) -> VectorStore:
    """
    Full ingestion pipeline for a GitHub repo.

    Returns a VectorStore loaded with all PR content, ready to query.
    Also persists the index to data/processed/.
    """
    print(f"[ingest] Fetching PRs from {owner}/{repo} (max {max_prs})...")
    docs: list[Document] = fetch_pr_documents(owner, repo, max_prs=max_prs)
    print(f"[ingest] Fetched {len(docs)} documents.")

    embedder = LocalEmbedder()
    store = VectorStore()

    # Chunk, embed, and add in batches
    batch_texts: list[str] = []
    batch_metas: list[dict] = []

    for doc in docs:
        chunks = chunk_text(doc.text)
        for i, chunk in enumerate(chunks):
            batch_texts.append(chunk)
            batch_metas.append({**doc.metadata, "chunk_index": i, "doc_id": doc.id})

    print(f"[ingest] Embedding {len(batch_texts)} chunks...")
    embeddings = embedder.embed_documents(batch_texts)

    store.add(batch_texts, embeddings, batch_metas)
    store.save()

    print(f"[ingest] Done. Index saved to data/processed/.")
    return store


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest GitHub PRs into Company Memory AI")
    parser.add_argument("--owner", required=True, help="GitHub org or user")
    parser.add_argument("--repo", required=True, help="Repository name")
    parser.add_argument("--max-prs", type=int, default=200, help="Max PRs to ingest")
    args = parser.parse_args()
    ingest(args.owner, args.repo, max_prs=args.max_prs)
