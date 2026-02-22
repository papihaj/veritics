"""
Ingestion script to load chunks from JSON, vectorize, and store in database and Chroma.
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.core.config import EMBEDDING_MODEL, PINECONE_INDEX_NAME
from app.db.schema import Chunk, SessionLocal
from app.extraction.vectorizer import Vectorizer, prepare_chunk_for_embedding
from app.models.pinecone_client import PineconeClient


def load_chunks_from_json(json_path: str) -> dict[str, Any]:
    """Load chunks from JSON file."""
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)


def generate_chunk_id(source: str, chunk_index: int) -> str:
    """Generate a unique ID for a chunk."""
    return f"{source}_{chunk_index}"


def process_text_chunk(chunk_data: dict[str, Any], source: str, chunk_index: int) -> dict[str, Any]:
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
            "source": source,
        },
    }


def process_table_chunk(
    chunk_data: dict[str, Any], source: str, chunk_index: int
) -> dict[str, Any]:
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
            "source": source,
        },
    }


def process_key_finding_chunk(
    chunk_data: dict[str, Any], source: str, chunk_index: int
) -> dict[str, Any]:
    """Process a key finding chunk and extract relevant fields."""
    return {
        "id": generate_chunk_id(source, chunk_index),
        "chunk_index": chunk_index,
        "chunk_type": "key_finding",
        "content": chunk_data.get("content", ""),
        "metadata": {
            "section_id": chunk_data.get("section_id"),
            "section_heading": chunk_data.get("section_heading"),
            "source": source,
        },
    }


def ingest_chunks(json_path: str, project_id: int, document_id: int = None) -> dict[str, Any]:
    """
    Main ingestion function: load chunks, vectorize, and store.

    Args:
        json_path: Path to chunks JSON file
        project_id: Project ID for namespace isolation (required)
        document_id: Optional database ID of the source document

    Returns:
        Dictionary with ingestion statistics
    """
    print(f"Loading chunks from {json_path}...")
    data = load_chunks_from_json(json_path)

    metadata = data.get("metadata", {})
    source = metadata.get("source", "unknown")

    # Initialize vectorizer and Pinecone client
    print("Initializing vectorizer...")
    vectorizer = Vectorizer()

    print("Initializing Pinecone client...")
    chroma_client = PineconeClient()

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

    # Prepare data for Pinecone
    chroma_ids = [chunk["id"] for chunk in all_chunks]
    chroma_documents = texts
    chroma_metadatas = []

    for chunk in all_chunks:
        # Flatten metadata for Pinecone - include project_id for filtering
        flat_metadata = {
            "project_id": str(project_id),
            "chunk_type": chunk["chunk_type"],
            "chunk_index": chunk["chunk_index"],
        }
        # Add metadata fields
        for key, value in chunk["metadata"].items():
            if value is not None and not isinstance(value, (dict, list)):
                flat_metadata[key] = str(value)

        chroma_metadatas.append(flat_metadata)

    # Store in Pinecone with project namespace
    print(f"Storing vectors in Pinecone (namespace: project_{project_id})...")
    chroma_client.add_chunks(
        ids=chroma_ids,
        embeddings=embeddings,
        documents=chroma_documents,
        metadatas=chroma_metadatas,
        namespace=f"project_{project_id}",
    )

    # Store in SQLite database
    print("Storing chunks in database...")
    for chunk in all_chunks:
        db_chunk = Chunk(
            document_id=document_id,
            project_id=project_id,
            chunk_index=chunk["chunk_index"],
            chunk_type=chunk["chunk_type"],
            content=chunk["content"],
            chunk_metadata=chunk["metadata"],
            chroma_id=chunk["id"],
            embedding_model=EMBEDDING_MODEL,
            created_at=datetime.utcnow(),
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
        "pinecone_index": PINECONE_INDEX_NAME,
        "namespace": f"project_{project_id}",
        "namespace_count": chroma_client.count(namespace=f"project_{project_id}"),
        "total_vectors": chroma_client.count(),
    }

    print("\n=== Ingestion Complete ===")
    print(f"Total chunks ingested: {stats['total_chunks']}")
    print(f"  - Text chunks: {stats['text_chunks']}")
    print(f"  - Table chunks: {stats['table_chunks']}")
    print(f"  - Key finding chunks: {stats['key_finding_chunks']}")
    print(f"Embedding model: {stats['embedding_model']}")
    print(f"Pinecone index: {stats['pinecone_index']}")
    print(f"Namespace: {stats['namespace']}")
    print(f"Vectors in namespace: {stats['namespace_count']}")
    print(f"Total vectors in index: {stats['total_vectors']}")

    return stats


if __name__ == "__main__":
    import argparse

    # Default to the ozempic chunks file
    default_path = (
        Path(__file__).parent.parent.parent / "data" / "outputs" / "chunk" / "ozempic_chunks.json"
    )

    parser = argparse.ArgumentParser(description="Ingest document chunks into Pinecone")
    parser.add_argument(
        "json_path",
        nargs="?",
        default=str(default_path),
        help="Path to chunks JSON file (default: data/outputs/chunk/ozempic_chunks.json)",
    )
    parser.add_argument(
        "--project-id",
        type=int,
        required=True,
        help="Project ID for namespace isolation (required)",
    )
    parser.add_argument(
        "--document-id",
        type=int,
        help="Optional document ID for database tracking",
    )

    args = parser.parse_args()

    if not Path(args.json_path).exists():
        print(f"Error: File not found: {args.json_path}")
        sys.exit(1)

    ingest_chunks(args.json_path, args.project_id, args.document_id)
