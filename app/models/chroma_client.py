"""
Chroma vector database client for storing and retrieving document chunks.
"""

import threading
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings
from app.core.config import CHROMA_DIR, CHROMA_COLLECTION_NAME


# Module-level singleton cache for ChromaClient instances
_chroma_cache: Dict[str, "ChromaClient"] = {}
_chroma_lock = threading.Lock()


class ChromaClient:
    """Wrapper for ChromaDB operations on pharmaceutical document chunks."""
    
    def __init__(self, persist_directory: str = None, collection_name: str = None):
        """
        Initialize ChromaDB client with persistent storage.
        
        Args:
            persist_directory: Path to store Chroma data (defaults to CHROMA_DIR)
            collection_name: Name of the collection (defaults to CHROMA_COLLECTION_NAME)
        """
        self.persist_directory = persist_directory or str(CHROMA_DIR)
        self.collection_name = collection_name or CHROMA_COLLECTION_NAME
        
        # Initialize ChromaDB with persistent storage
        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "Pharmaceutical document chunks with embeddings"}
        )
    
    def add_chunks(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]]
    ) -> None:
        """
        Add chunks with their embeddings to the collection.
        
        Args:
            ids: Unique identifiers for each chunk
            embeddings: Embedding vectors for each chunk
            documents: Text content of each chunk
            metadatas: Metadata dictionaries for each chunk
        """
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )
    
    def search(
        self,
        query_embedding: List[float],
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None,
        where_document: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Search for similar chunks using vector similarity.
        
        Args:
            query_embedding: Query vector to search for
            n_results: Number of results to return
            where: Filter on metadata (e.g., {"chunk_type": "text"})
            where_document: Filter on document content
            
        Returns:
            Dictionary with 'ids', 'distances', 'documents', and 'metadatas'
        """
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where,
            where_document=where_document
        )
        return results
    
    def search_by_text(
        self,
        query_text: str,
        vectorizer,
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Search using text query (automatically vectorized).
        
        Args:
            query_text: Text query to search for
            vectorizer: Vectorizer instance to embed the query
            n_results: Number of results to return
            where: Filter on metadata
            
        Returns:
            Dictionary with search results
        """
        query_embedding = vectorizer.embed_text(query_text)
        return self.search(query_embedding, n_results=n_results, where=where)
    
    def get_by_ids(self, ids: List[str]) -> Dict[str, Any]:
        """
        Retrieve chunks by their IDs.
        
        Args:
            ids: List of chunk IDs to retrieve
            
        Returns:
            Dictionary with chunk data
        """
        return self.collection.get(ids=ids)
    
    def delete_chunks(self, ids: List[str]) -> None:
        """
        Delete chunks from the collection.
        
        Args:
            ids: List of chunk IDs to delete
        """
        self.collection.delete(ids=ids)
    
    def count(self) -> int:
        """Get total number of chunks in the collection."""
        return self.collection.count()
    
    def reset_collection(self) -> None:
        """Delete all chunks from the collection (use with caution!)."""
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "Pharmaceutical document chunks with embeddings"}
        )


def get_chroma_client(
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None
) -> ChromaClient:
    """
    Get a cached ChromaClient instance (singleton pattern).

    This avoids creating multiple connections to the same database.
    Thread-safe for concurrent access.

    Args:
        persist_directory: Path to store Chroma data (defaults to CHROMA_DIR)
        collection_name: Name of the collection (defaults to CHROMA_COLLECTION_NAME)

    Returns:
        Cached ChromaClient instance
    """
    persist_dir = persist_directory or str(CHROMA_DIR)
    coll_name = collection_name or CHROMA_COLLECTION_NAME
    cache_key = f"{persist_dir}:{coll_name}"

    if cache_key not in _chroma_cache:
        with _chroma_lock:
            # Double-check inside lock
            if cache_key not in _chroma_cache:
                _chroma_cache[cache_key] = ChromaClient(persist_dir, coll_name)

    return _chroma_cache[cache_key]
