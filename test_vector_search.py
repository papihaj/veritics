"""
Quick test script to verify vector search functionality.
"""

from app.extraction.vectorizer import Vectorizer
from app.models.chroma_client import ChromaClient
from app.db.schema import SessionLocal, Chunk

def test_vector_search():
    """Test semantic search on ingested chunks."""
    
    print("Initializing vectorizer and Chroma client...")
    vectorizer = Vectorizer()
    chroma_client = ChromaClient()
    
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
            n_results=3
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
    db.close()
    
    print(f"Total chunks in database: {total}")
    print(f"  - Text: {text}")
    print(f"  - Tables: {table}")
    print(f"  - Key findings: {key_finding}")
    print(f"Total vectors in Chroma: {chroma_client.count()}")

if __name__ == "__main__":
    test_vector_search()
