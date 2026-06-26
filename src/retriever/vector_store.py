"""
FAISS vector store wrapper.

Stores document chunks and their embeddings. Persists index + metadata to
disk so you don't re-embed on every restart.
"""

from __future__ import annotations
import pickle
from pathlib import Path

import numpy as np

DEFAULT_INDEX_PATH = "data/processed/index.faiss"
DEFAULT_META_PATH = "data/processed/metadata.pkl"


class VectorStore:
    def __init__(self):
        import faiss  # noqa: PLC0415
        self._faiss = faiss
        self.index: "faiss.Index | None" = None
        self.documents: list[dict] = []  # parallel to index vectors

    # ------------------------------------------------------------------
    # Mutating operations
    # ------------------------------------------------------------------

    def add(self, texts: list[str], embeddings: list[list[float]], metadatas: list[dict]) -> None:
        """
        Add documents to the index.

        Args:
            texts:      Raw text of each chunk.
            embeddings: Float vectors, one per text.
            metadatas:  Arbitrary dicts (pr_number, url, etc.) per chunk.
        """
        vecs = np.array(embeddings, dtype="float32")
        dim = vecs.shape[1]

        if self.index is None:
            self.index = self._faiss.IndexFlatL2(dim)

        self.index.add(vecs)
        for text, meta in zip(texts, metadatas):
            self.documents.append({"text": text, "metadata": meta})

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def search(self, query_embedding: list[float], top_k: int = 5) -> list[dict]:
        """
        Return the top-k most similar chunks.

        Returns list of {"text": ..., "metadata": ..., "score": ...}.
        Score is L2 distance (lower = more similar).
        """
        if self.index is None or self.index.ntotal == 0:
            return []

        top_k = min(top_k, self.index.ntotal)
        vec = np.array([query_embedding], dtype="float32")
        distances, indices = self.index.search(vec, top_k)

        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx == -1:
                continue
            results.append({
                **self.documents[idx],
                "score": float(dist),
            })
        return results

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, index_path: str = DEFAULT_INDEX_PATH, meta_path: str = DEFAULT_META_PATH) -> None:
        Path(index_path).parent.mkdir(parents=True, exist_ok=True)
        self._faiss.write_index(self.index, index_path)
        with open(meta_path, "wb") as f:
            pickle.dump(self.documents, f)

    def load(self, index_path: str = DEFAULT_INDEX_PATH, meta_path: str = DEFAULT_META_PATH) -> None:
        self.index = self._faiss.read_index(index_path)
        with open(meta_path, "rb") as f:
            self.documents = pickle.load(f)
