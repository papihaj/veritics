from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.schema import Chunk
from app.models.chroma_client import get_chroma_client
from app.schemas import SearchRequest

router = APIRouter()


# ── Vector / chunk endpoints ───────────────────────────────────────────────


@router.post("/search/vectors")
async def vector_search(request: SearchRequest, user=Depends(get_current_user)):
    """Semantic search across document chunks using vector similarity.

    Note: searches across all projects. For project-scoped search use the
    project-specific RAG endpoints.
    """
    try:
        from app.extraction.vectorizer import get_vectorizer

        vectorizer = get_vectorizer()
        chroma_client = get_chroma_client()

        where_filter: dict | None = None
        if request.chunk_type and request.project_id:
            where_filter = {"$and": [{"chunk_type": request.chunk_type}, {"project_id": request.project_id}]}
        elif request.chunk_type:
            where_filter = {"chunk_type": request.chunk_type}
        elif request.project_id:
            where_filter = {"project_id": request.project_id}

        results = chroma_client.search_by_text(
            query_text=request.query,
            vectorizer=vectorizer,
            n_results=request.n_results,
            where=where_filter,
        )

        formatted_results = []
        if results["ids"] and len(results["ids"]) > 0:
            for i in range(len(results["ids"][0])):
                formatted_results.append(
                    {
                        "chunk_id": results["ids"][0][i],
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i],
                        "similarity_distance": results["distances"][0][i],
                    }
                )

        return {
            "query": request.query,
            "results_count": len(formatted_results),
            "results": formatted_results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@router.get("/chunks")
async def get_chunks(
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    chunk_type: str | None = Query(None),
    user=Depends(get_current_user),
):
    """Get chunks with pagination and optional type filter."""
    try:
        query = db.query(Chunk)
        if chunk_type:
            query = query.filter(Chunk.chunk_type == chunk_type)

        total_count = query.count()
        chunks = query.offset(skip).limit(limit).all()

        return {
            "total": total_count,
            "skip": skip,
            "limit": limit,
            "chunks": [
                {
                    "id": c.id,
                    "chunk_index": c.chunk_index,
                    "chunk_type": c.chunk_type,
                    "content": c.content[:500] + "..." if len(c.content) > 500 else c.content,
                    "chunk_metadata": c.chunk_metadata,
                    "chroma_id": c.chroma_id,
                    "embedding_model": c.embedding_model,
                }
                for c in chunks
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch chunks: {str(e)}")


@router.get("/chunks/{chunk_id}")
async def get_chunk_by_id(
    chunk_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get a single chunk by database ID."""
    try:
        chunk = db.query(Chunk).filter(Chunk.id == chunk_id).first()

        if not chunk:
            raise HTTPException(status_code=404, detail="Chunk not found")

        return {
            "id": chunk.id,
            "chunk_index": chunk.chunk_index,
            "chunk_type": chunk.chunk_type,
            "content": chunk.content,
            "chunk_metadata": chunk.chunk_metadata,
            "chroma_id": chunk.chroma_id,
            "embedding_model": chunk.embedding_model,
            "created_at": chunk.created_at,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch chunk: {str(e)}")


@router.get("/vector-stats")
async def get_vector_stats(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Vector database statistics (across all namespaces)."""
    try:
        chroma_client = get_chroma_client()

        total_chunks = db.query(Chunk).count()
        text_chunks = db.query(Chunk).filter(Chunk.chunk_type == "text").count()
        table_chunks = db.query(Chunk).filter(Chunk.chunk_type == "table").count()
        key_finding_chunks = db.query(Chunk).filter(Chunk.chunk_type == "key_finding").count()

        return {
            "database_chunks": total_chunks,
            "chroma_vectors": chroma_client.count(),
            "breakdown": {
                "text": text_chunks,
                "table": table_chunks,
                "key_finding": key_finding_chunks,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch stats: {str(e)}")
