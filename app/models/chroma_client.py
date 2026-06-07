"""
ChromaDB vector database client for storing and retrieving document chunks.
Project isolation uses the project_id metadata field; the namespace parameter
accepted by all methods matches PineconeClient's interface but is not used
for routing — it is extracted only by delete_namespace() to clean up by project.
"""

import threading
from typing import Any

import chromadb
from chromadb.config import Settings

from app.core.config import CHROMA_COLLECTION_NAME, CHROMA_DIR

_chroma_cache: dict[str, "ChromaClient"] = {}
_chroma_lock = threading.Lock()


class ChromaClient:
    """Wrapper for ChromaDB operations on pharmaceutical document chunks."""

    def __init__(self, persist_directory: str = None, collection_name: str = None):
        self.persist_directory = persist_directory or str(CHROMA_DIR)
        self.collection_name = collection_name or CHROMA_COLLECTION_NAME

        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(anonymized_telemetry=False, allow_reset=True),
        )

        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "Pharmaceutical document chunks with embeddings"},
        )

    def add_chunks(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
        namespace: str = "",
    ) -> None:
        self.collection.add(
            ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas
        )

    def search(
        self,
        query_embedding: list[float],
        n_results: int = 10,
        where: dict[str, Any] | None = None,
        where_document: dict[str, Any] | None = None,
        namespace: str = "",
    ) -> dict[str, Any]:
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where,
            where_document=where_document,
        )
        return results

    def search_by_text(
        self,
        query_text: str,
        vectorizer,
        n_results: int = 10,
        where: dict[str, Any] | None = None,
        namespace: str = "",
    ) -> dict[str, Any]:
        query_embedding = vectorizer.embed_text(query_text)
        return self.search(query_embedding, n_results=n_results, where=where)

    def get_by_ids(self, ids: list[str], namespace: str = "") -> dict[str, Any]:
        return self.collection.get(ids=ids)

    def delete_chunks(self, ids: list[str], namespace: str = "") -> None:
        self.collection.delete(ids=ids)

    def delete_namespace(self, namespace: str) -> None:
        """Delete all chunks for a project. namespace format: 'project_{project_id}'."""
        project_id = namespace.removeprefix("project_")
        try:
            self.collection.delete(where={"project_id": project_id})
        except Exception:
            pass

    def count(self, namespace: str = None) -> int:
        return self.collection.count()

    def reset_collection(self) -> None:
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "Pharmaceutical document chunks with embeddings"},
        )


def get_chroma_client(
    persist_directory: str | None = None, collection_name: str | None = None
) -> ChromaClient:
    """Return a cached ChromaClient instance (thread-safe singleton)."""
    persist_dir = persist_directory or str(CHROMA_DIR)
    coll_name = collection_name or CHROMA_COLLECTION_NAME
    cache_key = f"{persist_dir}:{coll_name}"

    if cache_key not in _chroma_cache:
        with _chroma_lock:
            if cache_key not in _chroma_cache:
                _chroma_cache[cache_key] = ChromaClient(persist_dir, coll_name)

    return _chroma_cache[cache_key]
