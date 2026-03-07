from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.security import supabase
from app.db.schema import Chunk
from app.models.pinecone_client import PineconeClient
from app.schemas import SearchRequest
from app.services.s3_service import delete_file as s3_delete
from app.services.s3_service import upload_file as s3_upload

router = APIRouter()


# ── Legacy file endpoints ──────────────────────────────────────────────────


@router.post("/upload")
async def upload_file(file: UploadFile, user=Depends(get_current_user)):
    """Upload a document to S3 and track in Supabase."""
    file_content = await file.read()
    s3_key = f"{user.id}/{file.filename}"

    s3_upload(s3_key, file_content)

    supabase.table("files").insert(
        {
            "user_id": user.id,
            "filename": file.filename,
            "s3_key": s3_key,
        }
    ).execute()

    return {"filename": file.filename, "status": "uploaded", "s3_key": s3_key}


@router.get("/files")
async def list_files(user=Depends(get_current_user)):
    """List all files for the current user."""
    response = supabase.table("files").select("*").eq("user_id", user.id).execute()
    return {"files": response.data}


@router.delete("/files/{s3_key:path}")
async def delete_file(s3_key: str, user=Depends(get_current_user)):
    """Delete a file from S3 and remove it from Supabase."""
    record = (
        supabase.table("files")
        .select("*")
        .eq("user_id", user.id)
        .eq("s3_key", s3_key)
        .execute()
    )

    if not record.data:
        raise HTTPException(status_code=404, detail="File not found")

    s3_delete(s3_key)
    supabase.table("files").delete().eq("user_id", user.id).eq("s3_key", s3_key).execute()

    return {"status": "deleted", "s3_key": s3_key}


# ── Vector / chunk endpoints ───────────────────────────────────────────────


@router.post("/search/vectors")
async def vector_search(request: SearchRequest, user=Depends(get_current_user)):
    """Semantic search across document chunks using vector similarity.

    Note: This is a legacy endpoint that searches across all projects.
    For project-scoped search, use the project-specific RAG endpoints.
    """
    try:
        from app.extraction.vectorizer import get_vectorizer

        vectorizer = get_vectorizer()
        chroma_client = PineconeClient()

        where_filter = {"chunk_type": request.chunk_type} if request.chunk_type else None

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
        chroma_client = PineconeClient()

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
