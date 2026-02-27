"""
Quick test script to verify vector search functionality.
"""

import sys

from app.db.schema import Chunk, SessionLocal
from app.extraction.vectorizer import Vectorizer
from app.models.pinecone_client import PineconeClient


def test_vector_search(project_id: int = 1):
    """Test semantic search on ingested chunks.
    
    Args:
        project_id: Project ID to search within (default: 1)
    """

    print("Initializing vectorizer and Pinecone client...")
    vectorizer = Vectorizer()
    chroma_client = PineconeClient()
    namespace = f"project_{project_id}"
    
    print(f"Searching in namespace: {namespace}")

    # Test queries
    queries = [
        "What are the pharmacokinetic properties of semaglutide?",
        "Tell me about retinopathy adverse events",
        "What is the dosing regimen?"
    ]

    for query in queries:
        print(f"\n{'='*80}")
        print(f"Query: {query}")
        print('='*80)

        results = chroma_client.search_by_text(
            query_text=query,
            vectorizer=vectorizer,
            n_results=3,
            namespace=namespace
        )

        if results["ids"] and len(results["ids"]) > 0:
            for i in range(len(results["ids"][0])):
                print(f"\n--- Result {i+1} ---")
                print(f"Chunk ID: {results['ids'][0][i]}")
                print(f"Distance: {results['distances'][0][i]:.4f}")
                print(f"Type: {results['metadatas'][0][i].get('chunk_type', 'N/A')}")
                print(f"Section: {results['metadatas'][0][i].get('section_heading', 'N/A')}")
                print(f"Content preview: {results['documents'][0][i][:200]}...")
        else:
            print("No results found")

    # Database stats
    print(f"\n{'='*80}")
    print("Database Statistics")
    print('='*80)
    db = SessionLocal()
    total = db.query(Chunk).count()
    text = db.query(Chunk).filter(Chunk.chunk_type == "text").count()
    table = db.query(Chunk).filter(Chunk.chunk_type == "table").count()
    key_finding = db.query(Chunk).filter(Chunk.chunk_type == "key_finding").count()
    
    # Project-specific counts
    project_total = db.query(Chunk).filter(Chunk.project_id == project_id).count()
    db.close()

    print(f"Total chunks in database: {total}")
    print(f"  - Text: {text}")
    print(f"  - Tables: {table}")
    print(f"  - Key findings: {key_finding}")
    print(f"\nProject {project_id} chunks: {project_total}")
    print(f"Vectors in namespace '{namespace}': {chroma_client.count(namespace=namespace)}")
    print(f"Total vectors in Pinecone index: {chroma_client.count()}")


if __name__ == "__main__":
    # Allow passing project_id as command line argument
    project_id = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print(f"Testing vector search for project {project_id}...")
    test_vector_search(project_id)
