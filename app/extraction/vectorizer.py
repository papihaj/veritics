"""
Vectorizer module for generating embeddings from text chunks.
Supports multiple embedding providers: HuggingFace, OpenAI, local models.
"""

from typing import List, Dict, Any
from sentence_transformers import SentenceTransformer
from app.core.config import EMBEDDING_PROVIDER, EMBEDDING_MODEL


class Vectorizer:
    """Generate embeddings for text chunks using configurable models."""
    
    def __init__(self, provider: str = None, model_name: str = None):
        """
        Initialize the vectorizer with specified provider and model.
        
        Args:
            provider: 'huggingface', 'openai', or 'local'
            model_name: Model identifier (e.g., 'all-MiniLM-L6-v2')
        """
        self.provider = provider or EMBEDDING_PROVIDER
        self.model_name = model_name or EMBEDDING_MODEL
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load the embedding model based on provider."""
        if self.provider == "huggingface":
            self.model = SentenceTransformer(self.model_name)
        elif self.provider == "openai":
            # TODO: Implement OpenAI embeddings
            raise NotImplementedError("OpenAI embeddings not yet implemented")
        elif self.provider == "local":
            # TODO: Implement local model loading
            raise NotImplementedError("Local embeddings not yet implemented")
        else:
            raise ValueError(f"Unknown embedding provider: {self.provider}")
    
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding vector for a single text.
        
        Args:
            text: Input text to embed
            
        Returns:
            Embedding vector as list of floats
        """
        if self.provider == "huggingface":
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        else:
            raise NotImplementedError(f"Embedding not implemented for {self.provider}")
    
    def embed_batch(self, texts: List[str], batch_size: int = 32, show_progress: bool = True) -> List[List[float]]:
        """
        Generate embeddings for multiple texts efficiently.
        
        Args:
            texts: List of input texts
            batch_size: Number of texts to process at once
            show_progress: Show progress bar
            
        Returns:
            List of embedding vectors
        """
        if self.provider == "huggingface":
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=show_progress,
                convert_to_numpy=True
            )
            return embeddings.tolist()
        else:
            raise NotImplementedError(f"Batch embedding not implemented for {self.provider}")
    
    def get_embedding_dimension(self) -> int:
        """Get the dimensionality of embeddings produced by this model."""
        if self.provider == "huggingface":
            return self.model.get_sentence_embedding_dimension()
        else:
            raise NotImplementedError(f"Dimension retrieval not implemented for {self.provider}")


def prepare_chunk_for_embedding(chunk: Dict[str, Any]) -> str:
    """
    Prepare a standardized chunk for embedding by adding section context.
    
    Args:
        chunk: Standardized chunk with 'content' and 'metadata' fields
        
    Returns:
        Text string optimized for embedding with section context
    """
    parts = []
    
    # Extract section heading from metadata (if exists)
    metadata = chunk.get("metadata", {})
    section_heading = metadata.get("section_heading")
    
    if section_heading:
        parts.append(f"Section: {section_heading}")
    
    # Add main content
    if chunk.get("content"):
        parts.append(chunk["content"])
    
    return "\n".join(parts)
