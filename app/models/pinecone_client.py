"""
Pinecone vector database client for storing and retrieving document chunks.
"""

import threading
from typing import Any

from pinecone import Pinecone, ServerlessSpec

from app.core.config import (
    EMBEDDING_DIMENSION,
    PINECONE_API_KEY,
    PINECONE_CLOUD,
    PINECONE_INDEX_NAME,
    PINECONE_REGION,
)

# Module-level singleton cache for PineconeClient instances
_pinecone_cache: dict[str, "PineconeClient"] = {}
_pinecone_lock = threading.Lock()


class PineconeClient:
    """Wrapper for Pinecone operations on pharmaceutical document chunks."""

    def __init__(self, index_name: str = None):
        """
        Initialize Pinecone client and connect to index.

        Args:
            index_name: Name of the Pinecone index (defaults to PINECONE_INDEX_NAME)
        """
        if not PINECONE_API_KEY:
            raise ValueError("PINECONE_API_KEY is required. Set it in your .env file.")

        self.index_name = index_name or PINECONE_INDEX_NAME
        self.pc = Pinecone(api_key=PINECONE_API_KEY)

        # Check if index exists, if not provide helpful error
        existing_indexes = [idx.name for idx in self.pc.list_indexes()]
        if self.index_name not in existing_indexes:
            raise ValueError(
                f"Pinecone index '{self.index_name}' not found. "
                f"Please create it first with dimensions={EMBEDDING_DIMENSION}, "
                f"metric='cosine', cloud='{PINECONE_CLOUD}', region='{PINECONE_REGION}'. "
                f"Existing indexes: {existing_indexes}"
            )

        # Connect to the index
        self.index = self.pc.Index(self.index_name)

    def add_chunks(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
        namespace: str = "",
    ) -> None:
        """
        Add chunks with their embeddings to the index.

        Args:
            ids: Unique identifiers for each chunk
            embeddings: Embedding vectors for each chunk
            documents: Text content of each chunk
            metadatas: Metadata dictionaries for each chunk
            namespace: Namespace to store chunks in (e.g., "project_1")
        """
        # Prepare vectors for upsert - include document content in metadata
        vectors = []
        for i, (vid, embedding, document, metadata) in enumerate(
            zip(ids, embeddings, documents, metadatas)
        ):
            # Add document text to metadata for retrieval
            full_metadata = {**metadata, "text": document}
            vectors.append({"id": vid, "values": embedding, "metadata": full_metadata})

        # Upsert in batches of 100 (Pinecone recommendation)
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i : i + batch_size]
            self.index.upsert(vectors=batch, namespace=namespace)

    def search(
        self,
        query_embedding: list[float],
        n_results: int = 10,
        where: dict[str, Any] | None = None,
        where_document: dict[str, Any] | None = None,
        namespace: str = "",
    ) -> dict[str, Any]:
        """
        Search for similar chunks using vector similarity.

        Args:
            query_embedding: Query vector to search for
            n_results: Number of results to return
            where: Filter on metadata (ChromaDB-style dict)
            where_document: Filter on document content (not implemented for Pinecone)
            namespace: Namespace to search in (e.g., "project_1")

        Returns:
            Dictionary with 'ids', 'distances', 'documents', and 'metadatas'
            (matching ChromaDB's return format)
        """
        # Convert ChromaDB-style where filter to Pinecone filter
        pinecone_filter = self._convert_filter(where) if where else None

        # Query Pinecone
        results = self.index.query(
            vector=query_embedding,
            top_k=n_results,
            filter=pinecone_filter,
            namespace=namespace,
            include_metadata=True,
        )

        # Convert Pinecone response to ChromaDB format for compatibility
        ids = [[match.id for match in results.matches]]
        distances = [[match.score for match in results.matches]]
        documents = [[match.metadata.get("text", "") for match in results.matches]]
        metadatas = [[self._extract_metadata(match.metadata) for match in results.matches]]

        return {"ids": ids, "distances": distances, "documents": documents, "metadatas": metadatas}

    def search_by_text(
        self,
        query_text: str,
        vectorizer,
        n_results: int = 10,
        where: dict[str, Any] | None = None,
        namespace: str = "",
    ) -> dict[str, Any]:
        """
        Search using text query (automatically vectorized).

        Args:
            query_text: Text query to search for
            vectorizer: Vectorizer instance to embed the query
            n_results: Number of results to return
            where: Filter on metadata
            namespace: Namespace to search in

        Returns:
            Dictionary with search results
        """
        query_embedding = vectorizer.embed_text(query_text)
        return self.search(
            query_embedding, n_results=n_results, where=where, namespace=namespace
        )

    def get_by_ids(self, ids: list[str], namespace: str = "") -> dict[str, Any]:
        """
        Retrieve chunks by their IDs.

        Args:
            ids: List of chunk IDs to retrieve
            namespace: Namespace to fetch from

        Returns:
            Dictionary with chunk data (ChromaDB-compatible format)
        """
        # Pinecone's fetch API
        response = self.index.fetch(ids=ids, namespace=namespace)

        # Convert to ChromaDB format
        vectors = response.vectors
        ids_list = list(vectors.keys())
        documents = [vectors[vid].metadata.get("text", "") for vid in ids_list]
        metadatas = [self._extract_metadata(vectors[vid].metadata) for vid in ids_list]

        return {"ids": ids_list, "documents": documents, "metadatas": metadatas}

    def delete_chunks(self, ids: list[str], namespace: str = "") -> None:
        """
        Delete chunks from the index.

        Args:
            ids: List of chunk IDs to delete
            namespace: Namespace to delete from
        """
        # Delete in batches of 1000 (Pinecone limit)
        batch_size = 1000
        for i in range(0, len(ids), batch_size):
            batch = ids[i : i + batch_size]
            self.index.delete(ids=batch, namespace=namespace)

    def delete_namespace(self, namespace: str) -> None:
        """
        Delete an entire namespace (e.g., when deleting a project).

        Args:
            namespace: Namespace to delete (e.g., "project_1")
        """
        self.index.delete(delete_all=True, namespace=namespace)

    def count(self, namespace: str = None) -> int:
        """
        Get total number of chunks in the index.

        Args:
            namespace: Optional namespace to count (None = all namespaces)

        Returns:
            Total vector count
        """
        stats = self.index.describe_index_stats()

        if namespace:
            # Count for specific namespace
            return stats.namespaces.get(namespace, {}).get("vector_count", 0)
        else:
            # Total across all namespaces
            return stats.total_vector_count

    def list_namespaces(self) -> list[str]:
        """
        List all namespaces in the index.

        Returns:
            List of namespace names
        """
        stats = self.index.describe_index_stats()
        return list(stats.namespaces.keys())

    def _convert_filter(self, where: dict[str, Any]) -> dict[str, Any]:
        """
        Convert ChromaDB-style filter to Pinecone filter format.

        ChromaDB uses simple dict: {"field": "value"} or {"$and": [...]}
        Pinecone uses similar syntax but may need conversion.

        Args:
            where: ChromaDB-style filter dict

        Returns:
            Pinecone-compatible filter dict
        """
        # Handle $and operator
        if "$and" in where:
            return {"$and": [self._convert_filter(f) for f in where["$and"]]}

        # Handle $or operator (if needed in future)
        if "$or" in where:
            return {"$or": [self._convert_filter(f) for f in where["$or"]]}

        # Simple field equality - Pinecone uses {"field": {"$eq": "value"}}
        # but also accepts {"field": "value"} shorthand
        return where

    def _extract_metadata(self, metadata: dict[str, Any]) -> dict[str, Any]:
        """
        Extract metadata without the 'text' field (which we store separately).

        Args:
            metadata: Full metadata dict from Pinecone

        Returns:
            Metadata dict without 'text' field
        """
        return {k: v for k, v in metadata.items() if k != "text"}


def get_pinecone_client(index_name: str | None = None) -> PineconeClient:
    """
    Get a cached PineconeClient instance (singleton pattern).

    This avoids creating multiple connections to the same index.
    Thread-safe for concurrent access.

    Args:
        index_name: Name of the Pinecone index (defaults to PINECONE_INDEX_NAME)

    Returns:
        Cached PineconeClient instance
    """
    idx_name = index_name or PINECONE_INDEX_NAME
    cache_key = idx_name

    if cache_key not in _pinecone_cache:
        with _pinecone_lock:
            # Double-check inside lock
            if cache_key not in _pinecone_cache:
                _pinecone_cache[cache_key] = PineconeClient(idx_name)

    return _pinecone_cache[cache_key]
