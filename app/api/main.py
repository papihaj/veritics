from fastapi import FastAPI, UploadFile, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import create_client, Client
import boto3
import os
from dotenv import load_dotenv
from pathlib import Path
from huggingface_hub import InferenceClient
from pydantic import BaseModel
from typing import Optional

from app.extraction.vectorizer import Vectorizer
from app.models.chroma_client import ChromaClient
from app.db.schema import SessionLocal, Chunk


class AuthRequest(BaseModel):
    email: str
    password: str


class SearchRequest(BaseModel):
    query: str
    n_results: int = 10
    chunk_type: Optional[str] = None  # 'text', 'table', 'key_finding'


class ChunkResponse(BaseModel):
    id: int
    chunk_index: int
    chunk_type: str
    content: str
    chunk_metadata: dict
    chroma_id: str
    embedding_model: str

#Path Loading
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)


#Setup for S3
s3_client = boto3.client(
    "s3",
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name=os.getenv("AWS_REGION"),
)

BUCKET_NAME = os.getenv("AWS_BUCKET_NAME")


# Supabase client
supabase: Client = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY")
)

# Auth scheme - expects "Bearer <token>" in header
security = HTTPBearer()


# Setup for Hugging Face
hf_client = InferenceClient(
    token=os.getenv("HUGGINGFACE_API_TOKEN")
)


app = FastAPI(title="Diligence Blank API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=False,  # Must be False when using allow_origins=["*"]
    allow_methods=["*"],
    allow_headers=["*"],
)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Validate the JWT token and return user info."""
    try:
        token = credentials.credentials
        user_response = supabase.auth.get_user(token)
        return user_response.user
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


@app.post("/signup")
async def signup(request: AuthRequest):
    """Create a new user account."""
    try:
        response = supabase.auth.sign_up({
            "email": request.email,
            "password": request.password
        })
        return {"message": "User created", "user_id": response.user.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/login")
async def login(request: AuthRequest):
    """Login and get access token."""
    try:
        response = supabase.auth.sign_in_with_password({
            "email": request.email,
            "password": request.password
        })
        return {
            "access_token": response.session.access_token,
            "token_type": "bearer"
        }
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid credentials")


        
@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "API is running"}


@app.get("/health")
async def health():
    """Health status endpoint."""
    return {"status": "ok"}

#TODO: Figure out types of docs permissable, formats to further enhance the uploads, is connected to users 
@app.post("/upload")
async def upload_file(file: UploadFile, user = Depends(get_current_user)):
    """Upload a document to S3 and track in database."""
    
    # Read the file content
    file_content = await file.read()
    
    # Create a unique S3 key to avoid overwrites
    s3_key = f"{user.id}/{file.filename}"
    
    # Upload to S3
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key=s3_key,
        Body=file_content,
    )
    
    # Track in Supabase
    supabase.table("files").insert({
        "user_id": user.id,
        "filename": file.filename,
        "s3_key": s3_key,
    }).execute()
    
    return {
        "filename": file.filename,
        "status": "uploaded",
        "s3_key": s3_key
    }

@app.get("/files")
async def list_files(user = Depends(get_current_user)):
    """List all files accessible to the current user (their own + team files)."""

    response = supabase.table("files").select("*").eq("user_id", user.id).execute()

    return {"files": response.data}


# ============================================
# DILIGENCE DATA ENDPOINTS (Placeholder)
# ============================================

@app.get("/projects")
async def get_projects(user = Depends(get_current_user)):
    """Get all projects for the current user."""
    # TODO: Implement project fetching from database
    return {"projects": []}


@app.get("/projects/{project_id}")
async def get_project(project_id: str, user = Depends(get_current_user)):
    """Get a specific project by ID."""
    # TODO: Implement single project fetching
    return {"project": None}


@app.get("/projects/{project_id}/key_findings")
async def get_key_findings(project_id: str, user = Depends(get_current_user)):
    """Get key findings/insights for a project."""
    # TODO: Implement key findings extraction from documents
    return {"key_findings": []}


@app.get("/projects/{project_id}/risks")
async def get_risks(project_id: str, user = Depends(get_current_user)):
    """Get risk analysis for a project."""
    # TODO: Implement risk analysis from documents
    return {"risks": []}


@app.get("/projects/{project_id}/molecule")
async def get_molecule_data(project_id: str, user = Depends(get_current_user)):
    """Get molecule/drug data for a project."""
    # TODO: Implement molecule data extraction
    return {"molecule": None}


@app.get("/projects/{project_id}/clinical_highlights")
async def get_clinical_highlights(project_id: str, user = Depends(get_current_user)):
    """Get clinical trial highlights for a project."""
    # TODO: Implement clinical data extraction
    return {"clinical_highlights": []}


@app.get("/projects/{project_id}/strategic_highlights")
async def get_strategic_highlights(project_id: str, user = Depends(get_current_user)):
    """Get strategic highlights for a project."""
    # TODO: Implement strategic analysis
    return {"strategic_highlights": []}


@app.get("/projects/{project_id}/market_potential")
async def get_market_potential(project_id: str, user = Depends(get_current_user)):
    """Get market potential analysis for a project."""
    # TODO: Implement market analysis
    return {"market_potential": None}


@app.get("/projects/{project_id}/assets")
async def get_asset_sections(project_id: str, user = Depends(get_current_user)):
    """Get asset hub sections (clinical, regulatory, manufacturing, IP, commercial)."""
    # TODO: Implement asset categorization from documents
    return {"assets": []}


@app.get("/projects/{project_id}/metrics")
async def get_metrics(project_id: str, user = Depends(get_current_user)):
    """Get overall diligence metrics for a project."""
    # TODO: Implement metrics calculation
    return {
        "metrics": {
            "risk_score": None,
            "completeness": None,
            "regulatory_readiness": None,
            "clinical_viability": None,
            "commercial_potential": None
        }
    }


@app.get("/projects/{project_id}/team_questions")
async def get_team_questions(project_id: str, user = Depends(get_current_user)):
    """Get team Q&A discussions for a project."""
    # TODO: Implement team questions storage/retrieval
    return {"team_questions": []}


@app.post("/projects/{project_id}/ask")
async def ask_question(project_id: str, question: str, user = Depends(get_current_user)):
    """Ask AI a question about the project documents."""
    # TODO: Implement RAG-based Q&A with HuggingFace
    return {"answer": None, "citations": []}


# ============================================
# VECTOR SEARCH ENDPOINTS
# ============================================

@app.post("/search/vectors")
async def vector_search(request: SearchRequest, user = Depends(get_current_user)):
    """
    Semantic search across document chunks using vector similarity.
    
    Args:
        request: SearchRequest with query text, number of results, and optional filters
        
    Returns:
        List of matching chunks with similarity scores
    """
    try:
        # Initialize vectorizer and Chroma client
        vectorizer = Vectorizer()
        chroma_client = ChromaClient()
        
        # Build metadata filter if chunk_type is specified
        where_filter = None
        if request.chunk_type:
            where_filter = {"chunk_type": request.chunk_type}
        
        # Perform vector search
        results = chroma_client.search_by_text(
            query_text=request.query,
            vectorizer=vectorizer,
            n_results=request.n_results,
            where=where_filter
        )
        
        # Format results
        formatted_results = []
        if results["ids"] and len(results["ids"]) > 0:
            for i in range(len(results["ids"][0])):
                formatted_results.append({
                    "chunk_id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "similarity_distance": results["distances"][0][i]
                })
        
        return {
            "query": request.query,
            "results_count": len(formatted_results),
            "results": formatted_results
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.get("/chunks")
async def get_chunks(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    chunk_type: Optional[str] = Query(None),
    user = Depends(get_current_user)
):
    """
    Get chunks from the database with pagination and filtering.
    
    Args:
        skip: Number of chunks to skip (for pagination)
        limit: Maximum number of chunks to return
        chunk_type: Filter by chunk type ('text', 'table', 'key_finding')
        
    Returns:
        List of chunks with metadata
    """
    try:
        db = SessionLocal()
        
        # Build query
        query = db.query(Chunk)
        
        # Apply filters
        if chunk_type:
            query = query.filter(Chunk.chunk_type == chunk_type)
        
        # Apply pagination
        chunks = query.offset(skip).limit(limit).all()
        
        # Get total count
        total_count = query.count()
        
        db.close()
        
        return {
            "total": total_count,
            "skip": skip,
            "limit": limit,
            "chunks": [
                {
                    "id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "chunk_type": chunk.chunk_type,
                    "content": chunk.content[:500] + "..." if len(chunk.content) > 500 else chunk.content,
                    "chunk_metadata": chunk.chunk_metadata,
                    "chroma_id": chunk.chroma_id,
                    "embedding_model": chunk.embedding_model
                }
                for chunk in chunks
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch chunks: {str(e)}")


@app.get("/chunks/{chunk_id}")
async def get_chunk_by_id(chunk_id: int, user = Depends(get_current_user)):
    """Get a specific chunk by database ID."""
    try:
        db = SessionLocal()
        chunk = db.query(Chunk).filter(Chunk.id == chunk_id).first()
        db.close()
        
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
            "created_at": chunk.created_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch chunk: {str(e)}")


@app.get("/vector-stats")
async def get_vector_stats(user = Depends(get_current_user)):
    """Get statistics about the vector database."""
    try:
        chroma_client = ChromaClient()
        db = SessionLocal()
        
        # Get counts from database
        total_chunks = db.query(Chunk).count()
        text_chunks = db.query(Chunk).filter(Chunk.chunk_type == "text").count()
        table_chunks = db.query(Chunk).filter(Chunk.chunk_type == "table").count()
        key_finding_chunks = db.query(Chunk).filter(Chunk.chunk_type == "key_finding").count()
        
        db.close()
        
        return {
            "database_chunks": total_chunks,
            "chroma_vectors": chroma_client.count(),
            "breakdown": {
                "text": text_chunks,
                "table": table_chunks,
                "key_finding": key_finding_chunks
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch stats: {str(e)}")