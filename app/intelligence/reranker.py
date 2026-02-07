"""
Cross-encoder reranker for improving retrieval quality.

After initial embedding-based retrieval returns a broad set of candidates,
the reranker scores each (query, chunk) pair with a cross-encoder to surface
the most relevant chunks for LLM context.
"""

import logging
import threading
from typing import Any

from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)

_reranker_instance: "ChunkReranker | None" = None
_reranker_lock = threading.Lock()

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class ChunkReranker:
    """Reranks retrieved chunks using a cross-encoder model."""

    def __init__(self, model_name: str = RERANKER_MODEL):
        self.model_name = model_name
        self.model = CrossEncoder(
            model_name,
            max_length=512,
            device="cpu",
            model_kwargs={"device_map": None, "low_cpu_mem_usage": False},
        )
        logger.info(f"Loaded reranker model: {model_name}")

    def rerank(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        top_k: int = 15,
    ) -> list[dict[str, Any]]:
        """Rerank chunks by relevance to query.

        Args:
            query: The search query or extraction question.
            chunks: List of chunk dicts with at least a 'content' key.
            top_k: Number of top chunks to return after reranking.

        Returns:
            Top-k chunks sorted by cross-encoder relevance score (descending).
        """
        if not chunks:
            return []

        if len(chunks) <= top_k:
            # Not enough chunks to rerank meaningfully — score them anyway
            # so callers get consistent rerank_score metadata.
            pairs = [(query, c.get("content", "")) for c in chunks]
            scores = self.model.predict(pairs).tolist()
            for chunk, score in zip(chunks, scores, strict=False):
                chunk["rerank_score"] = score
            chunks.sort(key=lambda c: c["rerank_score"], reverse=True)
            return chunks

        pairs = [(query, c.get("content", "")) for c in chunks]
        scores = self.model.predict(pairs).tolist()

        for chunk, score in zip(chunks, scores, strict=False):
            chunk["rerank_score"] = score

        # Sort by reranker score descending and take top_k
        chunks.sort(key=lambda c: c["rerank_score"], reverse=True)
        return chunks[:top_k]


def get_reranker() -> ChunkReranker:
    """Get a cached reranker instance (singleton, thread-safe)."""
    global _reranker_instance
    if _reranker_instance is None:
        with _reranker_lock:
            if _reranker_instance is None:
                _reranker_instance = ChunkReranker()
    return _reranker_instance
