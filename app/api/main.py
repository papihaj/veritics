from fastapi import FastAPI, UploadFile, HTTPException, Depends, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import create_client, Client
import boto3
import os
from dotenv import load_dotenv
from pathlib import Path
from huggingface_hub import InferenceClient
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

from app.extraction.vectorizer import Vectorizer
from app.models.chroma_client import ChromaClient
from app.db.schema import SessionLocal, Chunk, Project, ProjectFile, ProjectInsight
from app.extraction.pipeline import process_document_async
from app.intelligence.llm_client import (
    get_llm_client,
    build_context_from_chunks,
    MOLECULE_EXTRACTION_PROMPT,
    CLINICAL_EXTRACTION_PROMPT,
    STRATEGIC_EXTRACTION_PROMPT,
    RISK_EXTRACTION_PROMPT,
)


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


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    created_at: datetime
    file_count: int = 0


class ProjectFileResponse(BaseModel):
    id: int
    filename: str
    status: str
    error_message: Optional[str]
    uploaded_at: datetime
    processed_at: Optional[datetime]


class KeyFindingResponse(BaseModel):
    id: int
    content: str
    chunk_type: str
    section_heading: Optional[str]
    page: Optional[int]
    source: Optional[str]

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
# PROJECT ENDPOINTS
# ============================================

@app.post("/projects")
async def create_project(project: ProjectCreate, user = Depends(get_current_user)):
    """Create a new diligence project."""
    try:
        db = SessionLocal()
        new_project = Project(
            user_id=user.id,
            name=project.name,
            description=project.description
        )
        db.add(new_project)
        db.commit()
        db.refresh(new_project)
        db.close()

        return {
            "id": new_project.id,
            "name": new_project.name,
            "description": new_project.description,
            "created_at": new_project.created_at
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create project: {str(e)}")


@app.get("/projects")
async def get_projects(user = Depends(get_current_user)):
    """Get all projects for the current user with file counts."""
    try:
        db = SessionLocal()
        projects = db.query(Project).filter(Project.user_id == user.id).all()

        result = []
        for proj in projects:
            file_count = db.query(ProjectFile).filter(ProjectFile.project_id == proj.id).count()
            result.append({
                "id": proj.id,
                "name": proj.name,
                "description": proj.description,
                "created_at": proj.created_at,
                "updated_at": proj.updated_at,
                "file_count": file_count
            })

        db.close()
        return {"projects": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch projects: {str(e)}")


@app.get("/projects/{project_id}")
async def get_project(project_id: int, user = Depends(get_current_user)):
    """Get a specific project by ID with its files."""
    try:
        db = SessionLocal()
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
        db.close()

        return {
            "project": {
                "id": project.id,
                "name": project.name,
                "description": project.description,
                "created_at": project.created_at,
                "updated_at": project.updated_at,
                "files": [
                    {
                        "id": f.id,
                        "filename": f.filename,
                        "status": f.status,
                        "error_message": f.error_message,
                        "uploaded_at": f.uploaded_at,
                        "processed_at": f.processed_at
                    }
                    for f in files
                ]
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch project: {str(e)}")


@app.post("/projects/{project_id}/files")
async def upload_project_file(
    project_id: int,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    user = Depends(get_current_user)
):
    """Upload a file to a project and trigger background processing."""
    db = SessionLocal()

    try:
        # Verify project exists and belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Read file content
        file_content = await file.read()

        # Create S3 key with project structure
        s3_key = f"{user.id}/{project_id}/{file.filename}"

        # Upload to S3
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=s3_key,
            Body=file_content,
        )

        # Create ProjectFile record
        project_file = ProjectFile(
            project_id=project_id,
            filename=file.filename,
            s3_key=s3_key,
            status="pending"
        )
        db.add(project_file)
        db.commit()
        db.refresh(project_file)

        # Trigger background processing
        background_tasks.add_task(
            process_document_async,
            project_file_id=project_file.id,
            project_id=project_id
        )

        return {
            "id": project_file.id,
            "filename": project_file.filename,
            "status": "pending",
            "message": "File uploaded, processing started"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {str(e)}")
    finally:
        db.close()


@app.get("/projects/{project_id}/files/{file_id}/status")
async def get_file_status(project_id: int, file_id: int, user = Depends(get_current_user)):
    """Get the processing status of a project file."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # Get file
        project_file = db.query(ProjectFile).filter(
            ProjectFile.id == file_id,
            ProjectFile.project_id == project_id
        ).first()

        if not project_file:
            db.close()
            raise HTTPException(status_code=404, detail="File not found")

        # Get chunk count if processed
        chunk_count = None
        if project_file.status == "completed" and project_file.document_id:
            chunk_count = db.query(Chunk).filter(
                Chunk.document_id == project_file.document_id
            ).count()

        db.close()

        return {
            "id": project_file.id,
            "filename": project_file.filename,
            "status": project_file.status,
            "error_message": project_file.error_message,
            "uploaded_at": project_file.uploaded_at,
            "processed_at": project_file.processed_at,
            "chunk_count": chunk_count
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch file status: {str(e)}")


@app.delete("/projects/{project_id}/files/{file_id}")
async def delete_project_file(project_id: int, file_id: int, user = Depends(get_current_user)):
    """Delete a file from a project, including S3, chunks, and database records."""
    db = SessionLocal()

    try:
        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        # Get the file
        project_file = db.query(ProjectFile).filter(
            ProjectFile.id == file_id,
            ProjectFile.project_id == project_id
        ).first()

        if not project_file:
            raise HTTPException(status_code=404, detail="File not found")

        # Delete from S3
        try:
            s3_client.delete_object(Bucket=BUCKET_NAME, Key=project_file.s3_key)
        except Exception as e:
            print(f"Warning: Failed to delete from S3: {e}")

        # Delete chunks from ChromaDB
        if project_file.document_id:
            try:
                chroma_client = ChromaClient()
                # Get chunk IDs for this document
                chunks = db.query(Chunk).filter(
                    Chunk.document_id == project_file.document_id
                ).all()
                chunk_ids = [c.chroma_id for c in chunks if c.chroma_id]
                if chunk_ids:
                    chroma_client.delete_chunks(chunk_ids)
            except Exception as e:
                print(f"Warning: Failed to delete from ChromaDB: {e}")

            # Delete chunks from SQLite (cascade should handle this, but being explicit)
            db.query(Chunk).filter(Chunk.document_id == project_file.document_id).delete()

            # Delete the document record
            from app.db.schema import Document
            db.query(Document).filter(Document.id == project_file.document_id).delete()

        # Delete the project file record
        db.delete(project_file)
        db.commit()

        return {"message": "File deleted successfully", "file_id": file_id}

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete file: {str(e)}")
    finally:
        db.close()


@app.get("/projects/{project_id}/key_findings")
async def get_key_findings(project_id: int, user = Depends(get_current_user)):
    """Get key findings for a project from processed documents."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # Query chunks marked as key findings for this project
        key_finding_chunks = db.query(Chunk).filter(
            Chunk.project_id == project_id,
            Chunk.is_key_finding == True
        ).all()

        db.close()

        # Format results
        key_findings = []
        for chunk in key_finding_chunks:
            metadata = chunk.chunk_metadata or {}
            key_findings.append({
                "id": chunk.id,
                "content": chunk.content,
                "chunk_type": chunk.chunk_type,
                "section_heading": metadata.get("section_heading"),
                "page": metadata.get("start_page"),
                "source": metadata.get("source")
            })

        return {"key_findings": key_findings}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch key findings: {str(e)}")


@app.get("/projects/{project_id}/risks")
async def get_risks(project_id: int, user = Depends(get_current_user)):
    """Get risk analysis for a project from stored insights."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # First, try to get pre-extracted insights from database
        insights = db.query(ProjectInsight).filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "risk"
        ).order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc()).all()

        if insights:
            risks = []
            for insight in insights:
                metadata = insight.extra_data or {}
                # Map importance to severity for backward compatibility
                severity = insight.importance.title() if insight.importance else "Medium"
                risks.append({
                    "id": insight.id,
                    "content": insight.content,
                    "category": insight.title or "General",
                    "severity": severity,
                    "evidence": metadata.get("evidence"),
                    "mitigation": metadata.get("mitigation"),
                    "source": metadata.get("source")
                })
            db.close()
            return {"risks": risks}

        # Fallback: on-demand extraction for older projects
        db.close()

        vectorizer = Vectorizer()
        chroma_client = ChromaClient()

        risk_queries = [
            "What are the safety risks and adverse events?",
            "What regulatory risks exist?",
            "What clinical development risks are present?",
        ]

        risk_chunks = []
        seen_ids = set()

        for query in risk_queries:
            results = chroma_client.search_by_text(
                query_text=query,
                vectorizer=vectorizer,
                n_results=5,
                where={"project_id": str(project_id)}
            )

            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    chunk_id = results["ids"][0][i]
                    if chunk_id not in seen_ids:
                        seen_ids.add(chunk_id)
                        risk_chunks.append({
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "distance": results["distances"][0][i]
                        })

        if not risk_chunks:
            return {"risks": []}

        risk_chunks.sort(key=lambda x: x["distance"])
        top_chunks = risk_chunks[:15]

        context = build_context_from_chunks(top_chunks)
        llm = get_llm_client()
        prompt = RISK_EXTRACTION_PROMPT.format(context=context)

        extracted_data = llm.generate_json(
            prompt,
            system_prompt="You are a pharmaceutical risk analyst. Identify and clearly describe risks."
        )

        extracted_risks = extracted_data.get("risks", [])
        risks = []

        for idx, risk in enumerate(extracted_risks):
            risks.append({
                "id": idx + 1,
                "content": risk.get("description", ""),
                "category": risk.get("category", "General"),
                "severity": risk.get("severity", "Medium"),
                "evidence": risk.get("evidence"),
                "mitigation": risk.get("mitigation"),
                "source": top_chunks[0]["metadata"].get("source") if top_chunks else None
            })

        return {"risks": risks}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch risks: {str(e)}")


@app.get("/projects/{project_id}/molecule")
async def get_molecule_data(project_id: int, user = Depends(get_current_user)):
    """Get molecule/drug data for a project using RAG with LLM extraction."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # Search for molecule-related chunks using semantic search
        vectorizer = Vectorizer()
        chroma_client = ChromaClient()

        # Questions to find relevant molecule information
        molecule_queries = [
            "What is the name and mechanism of action of the drug or molecule?",
            "What is the biological target and how does the compound interact with it?",
            "What disease or condition is this drug being developed to treat?",
            "What is the chemical structure, formulation, or drug class?",
            "What clinical development phase is this molecule in?"
        ]

        molecule_chunks = []
        seen_ids = set()

        for query in molecule_queries:
            results = chroma_client.search_by_text(
                query_text=query,
                vectorizer=vectorizer,
                n_results=5,
                where={"project_id": str(project_id)}
            )

            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    chunk_id = results["ids"][0][i]
                    if chunk_id not in seen_ids:
                        seen_ids.add(chunk_id)
                        molecule_chunks.append({
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "distance": results["distances"][0][i]
                        })

        db.close()

        if not molecule_chunks:
            return {"molecule": None}

        # Sort by relevance and take top results
        molecule_chunks.sort(key=lambda x: x["distance"])
        top_chunks = molecule_chunks[:15]

        # Build context for LLM
        context = build_context_from_chunks(top_chunks)

        # Use LLM to extract structured information
        llm = get_llm_client()
        prompt = MOLECULE_EXTRACTION_PROMPT.format(context=context)

        extracted_data = llm.generate_json(
            prompt,
            system_prompt="You are an expert pharmaceutical analyst. Extract accurate information from documents. Only include information that is explicitly stated."
        )

        # Combine LLM extraction with source chunks
        molecule_data = {
            "name": extracted_data.get("name"),
            "mechanism": extracted_data.get("mechanism_of_action"),
            "target": extracted_data.get("target"),
            "indication": extracted_data.get("indication"),
            "phase": extracted_data.get("phase"),
            "chemical_class": extracted_data.get("chemical_class"),
            "route_of_administration": extracted_data.get("route_of_administration"),
            "key_findings": extracted_data.get("key_findings", []),
            "chunks": [
                {
                    "content": chunk["content"][:500],
                    "section": chunk["metadata"].get("section_heading"),
                    "page": chunk["metadata"].get("start_page"),
                    "source": chunk["metadata"].get("source")
                }
                for chunk in top_chunks[:5]  # Include top 5 source chunks
            ]
        }

        return {"molecule": molecule_data}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch molecule data: {str(e)}")


@app.get("/projects/{project_id}/clinical_highlights")
async def get_clinical_highlights(project_id: int, user = Depends(get_current_user)):
    """Get clinical trial highlights for a project from stored insights."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # First, try to get pre-extracted insights from database
        insights = db.query(ProjectInsight).filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "clinical"
        ).order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc()).all()

        if insights:
            # Return stored insights
            clinical_highlights = []
            for insight in insights:
                metadata = insight.extra_data or {}
                clinical_highlights.append({
                    "id": insight.id,
                    "content": insight.content,
                    "title": insight.title,
                    "trial_phase": metadata.get("trial_phase"),
                    "endpoint": metadata.get("endpoint"),
                    "result": metadata.get("result"),
                    "statistical_significance": metadata.get("statistical_significance"),
                    "patient_population": metadata.get("patient_population"),
                    "source": metadata.get("source")
                })
            db.close()
            return {"clinical_highlights": clinical_highlights}

        # Fallback: on-demand extraction for older projects
        db.close()

        vectorizer = Vectorizer()
        chroma_client = ChromaClient()

        clinical_queries = [
            "What were the primary and secondary endpoints of the clinical trial?",
            "What efficacy results were observed in the clinical study?",
            "What safety data and adverse events were reported?",
        ]

        clinical_chunks = []
        seen_ids = set()

        for query in clinical_queries:
            results = chroma_client.search_by_text(
                query_text=query,
                vectorizer=vectorizer,
                n_results=5,
                where={"project_id": str(project_id)}
            )

            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    chunk_id = results["ids"][0][i]
                    if chunk_id not in seen_ids:
                        seen_ids.add(chunk_id)
                        clinical_chunks.append({
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "distance": results["distances"][0][i]
                        })

        if not clinical_chunks:
            return {"clinical_highlights": []}

        clinical_chunks.sort(key=lambda x: x["distance"])
        top_chunks = clinical_chunks[:15]

        context = build_context_from_chunks(top_chunks)
        llm = get_llm_client()
        prompt = CLINICAL_EXTRACTION_PROMPT.format(context=context)

        extracted_data = llm.generate_json(
            prompt,
            system_prompt="You are a clinical trials expert. Extract and summarize clinical information clearly. Transform raw data into readable insights."
        )

        highlights = extracted_data.get("highlights", [])
        clinical_highlights = []

        for idx, highlight in enumerate(highlights):
            clinical_highlights.append({
                "id": idx + 1,
                "content": highlight.get("content", ""),
                "title": highlight.get("title"),
                "trial_phase": highlight.get("trial_phase"),
                "endpoint": highlight.get("endpoint_type"),
                "result": highlight.get("result"),
                "statistical_significance": highlight.get("statistical_significance"),
                "patient_population": highlight.get("patient_population"),
                "source": top_chunks[0]["metadata"].get("source") if top_chunks else None
            })

        return {"clinical_highlights": clinical_highlights}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch clinical highlights: {str(e)}")


@app.get("/projects/{project_id}/strategic_highlights")
async def get_strategic_highlights(project_id: int, user = Depends(get_current_user)):
    """Get strategic highlights for a project using RAG with LLM extraction."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # Search for strategic-related chunks using semantic search
        vectorizer = Vectorizer()
        chroma_client = ChromaClient()

        # Questions to find relevant strategic information
        strategic_queries = [
            "What is the market opportunity and commercial potential for this drug?",
            "Who are the main competitors and what is the competitive differentiation?",
            "What is the regulatory strategy and pathway to approval?",
            "Are there any partnership or licensing opportunities mentioned?",
            "What is the intellectual property and patent status?",
            "What are the key commercial considerations and market access factors?"
        ]

        strategic_chunks = []
        seen_ids = set()

        for query in strategic_queries:
            results = chroma_client.search_by_text(
                query_text=query,
                vectorizer=vectorizer,
                n_results=5,
                where={"project_id": str(project_id)}
            )

            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    chunk_id = results["ids"][0][i]
                    if chunk_id not in seen_ids:
                        seen_ids.add(chunk_id)
                        strategic_chunks.append({
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "distance": results["distances"][0][i]
                        })

        db.close()

        if not strategic_chunks:
            return {"strategic_highlights": []}

        # Sort by relevance and take top results
        strategic_chunks.sort(key=lambda x: x["distance"])
        top_chunks = strategic_chunks[:20]

        # Build context for LLM
        context = build_context_from_chunks(top_chunks)

        # Use LLM to extract structured information
        llm = get_llm_client()
        prompt = STRATEGIC_EXTRACTION_PROMPT.format(context=context)

        extracted_data = llm.generate_json(
            prompt,
            system_prompt="You are a biotech strategy consultant. Extract strategic business insights from documents. Focus on actionable intelligence for investment decisions."
        )

        # Format as strategic highlights
        highlights = extracted_data.get("highlights", [])
        strategic_highlights = []

        for idx, highlight in enumerate(highlights):
            strategic_highlights.append({
                "id": idx + 1,
                "content": highlight.get("content", ""),
                "category": highlight.get("category", "General"),
                "importance": highlight.get("importance", "Medium"),
                "actionable_insight": highlight.get("actionable_insight"),
                "source": top_chunks[0]["metadata"].get("source") if top_chunks else None
            })

        return {"strategic_highlights": strategic_highlights}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch strategic highlights: {str(e)}")


@app.get("/projects/{project_id}/market_potential")
async def get_market_potential(project_id: int, user = Depends(get_current_user)):
    """Get market potential analysis for a project."""
    # TODO: Implement market analysis
    return {"market_potential": None}


@app.get("/projects/{project_id}/assets")
async def get_asset_sections(project_id: int, user = Depends(get_current_user)):
    """Get asset hub sections from pre-extracted insights stored in database."""
    try:
        db = SessionLocal()

        # Verify project belongs to user
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user.id
        ).first()

        if not project:
            db.close()
            raise HTTPException(status_code=404, detail="Project not found")

        # Define category display info
        category_info = {
            "clinical": {
                "name": "Clinical",
                "description": "Clinical trial data, efficacy results, safety profiles, and patient outcomes"
            },
            "regulatory": {
                "name": "Regulatory",
                "description": "FDA/EMA submissions, approval status, regulatory pathways, and designations"
            },
            "manufacturing": {
                "name": "Manufacturing & CMC",
                "description": "Chemistry, manufacturing, controls, formulation, and production details"
            },
            "ip": {
                "name": "Intellectual Property",
                "description": "Patent landscape, exclusivity periods, and IP strategy"
            },
            "commercial": {
                "name": "Commercial",
                "description": "Market analysis, competitive landscape, pricing, and commercialization"
            },
            "strategic": {
                "name": "Strategic",
                "description": "Strategic insights, partnership opportunities, and market positioning"
            },
            "risk": {
                "name": "Risk Analysis",
                "description": "Identified risks, concerns, and mitigation strategies"
            },
        }

        # Query pre-extracted insights from database
        insights = db.query(ProjectInsight).filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category.in_(category_info.keys())
        ).order_by(
            ProjectInsight.category,
            ProjectInsight.importance.desc(),
            ProjectInsight.created_at.desc()
        ).all()

        db.close()

        # Group insights by category
        category_items = {}
        for insight in insights:
            cat = insight.category
            if cat not in category_items:
                category_items[cat] = []

            metadata = insight.extra_data or {}
            item = {
                "id": insight.id,
                "title": insight.title or f"{cat.title()} Finding",
                "content": insight.content,
                "source": metadata.get("source"),
                "page": metadata.get("start_page"),
                "importance": insight.importance or "medium",
                "tags": metadata.get("tags", [])
            }
            category_items[cat].append(item)

        # Build response with category metadata
        assets = []
        for cat_key, info in category_info.items():
            if cat_key in category_items and category_items[cat_key]:
                assets.append({
                    "category": info["name"],
                    "description": info["description"],
                    "items": category_items[cat_key][:20],  # Limit to 20 items
                    "total_count": len(category_items[cat_key])
                })

        return {"assets": assets}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch assets: {str(e)}")


@app.get("/projects/{project_id}/metrics")
async def get_metrics(project_id: int, user = Depends(get_current_user)):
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
async def get_team_questions(project_id: int, user = Depends(get_current_user)):
    """Get team Q&A discussions for a project."""
    # TODO: Implement team questions storage/retrieval
    return {"team_questions": []}


@app.post("/projects/{project_id}/ask")
async def ask_question(project_id: int, question: str, user = Depends(get_current_user)):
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