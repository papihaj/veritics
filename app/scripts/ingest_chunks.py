"""
Ingestion script to load chunks from JSON, vectorize, and store in database and Chroma.
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.extraction.vectorizer import Vectorizer, prepare_chunk_for_embedding
from app.models.chroma_client import ChromaClient
from app.db.schema import SessionLocal, Chunk, Document
from app.config import EMBEDDING_MODEL


def load_chunks_from_json(json_path: str) -> Dict[str, Any]:
    """Load chunks from JSON file."""
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def generate_chunk_id(source: str, chunk_index: int) -> str:
    """Generate a unique ID for a chunk."""
    return f"{source}_{chunk_index}"


def process_text_chunk(chunk_data: Dict[str, Any], source: str, chunk_index: int) -> Dict[str, Any]:
    """Process a text chunk and extract relevant fields."""
    return {
        "id": generate_chunk_id(source, chunk_index),
        "chunk_index": chunk_index,
        "chunk_type": "text",
        "content": chunk_data.get("content", ""),
        "metadata": {
            "section_id": chunk_data.get("section_id"),
            "section_heading": chunk_data.get("section_heading"),
            "page": chunk_data.get("page"),
            "tokens": chunk_data.get("tokens"),
            "source": source
        }
    }


def process_table_chunk(chunk_data: Dict[str, Any], source: str, chunk_index: int) -> Dict[str, Any]:
    """Process a table chunk and extract relevant fields."""
    # Combine table caption and data for embedding
    content_parts = []
    if chunk_data.get("table_caption"):
        content_parts.append(f"Table: {chunk_data['table_caption']}")
    if chunk_data.get("table_text"):
        content_parts.append(chunk_data["table_text"])
    
    return {
        "id": generate_chunk_id(source, chunk_index),
        "chunk_index": chunk_index,
        "chunk_type": "table",
        "content": "\n".join(content_parts),
        "metadata": {
            "section_id": chunk_data.get("section_id"),
            "section_heading": chunk_data.get("section_heading"),
            "page": chunk_data.get("page"),
            "table_caption": chunk_data.get("table_caption"),
            "table_index": chunk_data.get("table_index"),
            "tokens": chunk_data.get("tokens"),
            "source": source
        }
    }


def process_key_finding_chunk(chunk_data: Dict[str, Any], source: str, chunk_index: int) -> Dict[str, Any]:
    """Process a key finding chunk and extract relevant fields."""
    return {
        "id": generate_chunk_id(source, chunk_index),
        "chunk_index": chunk_index,
        "chunk_type": "key_finding",
        "content": chunk_data.get("content", ""),
        "metadata": {
            "section_id": chunk_data.get("section_id"),
            "section_heading": chunk_data.get("section_heading"),
            "source": source
        }
    }


def ingest_chunks(json_path: str, document_id: int = None) -> Dict[str, Any]:
    """
    Main ingestion function: load chunks, vectorize, and store.
    
    Args:
        json_path: Path to chunks JSON file
        document_id: Optional database ID of the source document
        
    Returns:
        Dictionary with ingestion statistics
    """
    print(f"Loading chunks from {json_path}...")
    data = load_chunks_from_json(json_path)
    
    metadata = data.get("metadata", {})
    source = metadata.get("source", "unknown")
    
    # Initialize vectorizer and Chroma client
    print("Initializing vectorizer...")
    vectorizer = Vectorizer()
    
    print("Initializing Chroma client...")
    chroma_client = ChromaClient()
    
    # Initialize database session
    db = SessionLocal()
    
    # Process all chunks
    all_chunks = []
    chunk_counter = 0
    
    # Process key findings
    if "key_findings" in data:
        for kf in data["key_findings"]:
            chunk = process_key_finding_chunk(kf, source, chunk_counter)
            all_chunks.append(chunk)
            chunk_counter += 1
    
    # Process text chunks
    if "chunks" in data:
        for tc in data["chunks"]:
            if tc.get("chunk_type") == "text":
                chunk = process_text_chunk(tc, source, chunk_counter)
                all_chunks.append(chunk)
                chunk_counter += 1
    
    # Process table chunks
    if "chunks" in data:
        for tc in data["chunks"]:
            if tc.get("chunk_type") == "table":
                chunk = process_table_chunk(tc, source, chunk_counter)
                all_chunks.append(chunk)
                chunk_counter += 1
    
    print(f"Processed {len(all_chunks)} chunks")
    
    # Generate embeddings in batch
    print("Generating embeddings...")
    texts = [prepare_chunk_for_embedding(chunk) for chunk in all_chunks]
    embeddings = vectorizer.embed_batch(texts, batch_size=32, show_progress=True)
    
    # Prepare data for Chroma
    chroma_ids = [chunk["id"] for chunk in all_chunks]
    chroma_documents = texts
    chroma_metadatas = []
    
    for chunk in all_chunks:
        # Flatten metadata for Chroma (convert nested dicts to strings)
        flat_metadata = {
            "chunk_type": chunk["chunk_type"],
            "chunk_index": chunk["chunk_index"],
        }
        # Add metadata fields
        for key, value in chunk["metadata"].items():
            if value is not None and not isinstance(value, (dict, list)):
                flat_metadata[key] = str(value)
        
        chroma_metadatas.append(flat_metadata)
    
    # Store in Chroma
    print("Storing vectors in Chroma...")
    chroma_client.add_chunks(
        ids=chroma_ids,
        embeddings=embeddings,
        documents=chroma_documents,
        metadatas=chroma_metadatas
    )
    
    # Store in SQLite database
    print("Storing chunks in database...")
    for chunk in all_chunks:
        db_chunk = Chunk(
            document_id=document_id,
            chunk_index=chunk["chunk_index"],
            chunk_type=chunk["chunk_type"],
            content=chunk["content"],
            chunk_metadata=chunk["metadata"],
            chroma_id=chunk["id"],
            embedding_model=EMBEDDING_MODEL,
            created_at=datetime.utcnow()
        )
        db.add(db_chunk)
    
    db.commit()
    db.close()
    
    stats = {
        "total_chunks": len(all_chunks),
        "text_chunks": sum(1 for c in all_chunks if c["chunk_type"] == "text"),
        "table_chunks": sum(1 for c in all_chunks if c["chunk_type"] == "table"),
        "key_finding_chunks": sum(1 for c in all_chunks if c["chunk_type"] == "key_finding"),
        "source": source,
        "embedding_model": EMBEDDING_MODEL,
        "chroma_count": chroma_client.count()
    }
    
    print("\n=== Ingestion Complete ===")
    print(f"Total chunks ingested: {stats['total_chunks']}")
    print(f"  - Text chunks: {stats['text_chunks']}")
    print(f"  - Table chunks: {stats['table_chunks']}")
    print(f"  - Key finding chunks: {stats['key_finding_chunks']}")
    print(f"Embedding model: {stats['embedding_model']}")
    print(f"Total vectors in Chroma: {stats['chroma_count']}")
    
    return stats


if __name__ == "__main__":
    # Default to the ozempic chunks file
    default_path = Path(__file__).parent.parent.parent / "data" / "outputs" / "chunk" / "ozempic_chunks.json"
    
    if len(sys.argv) > 1:
        json_path = sys.argv[1]
    else:
        json_path = str(default_path)
    
    if not Path(json_path).exists():
        print(f"Error: File not found: {json_path}")
        sys.exit(1)
    
    ingest_chunks(json_path)
