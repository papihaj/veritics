from fastapi import FastAPI, UploadFile, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import create_client, Client
import boto3
import os
from dotenv import load_dotenv
from pathlib import Path
from huggingface_hub import InferenceClient
from pydantic import BaseModel


class AuthRequest(BaseModel):
    email: str
    password: str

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
    except Exception as e:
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
    except Exception as e:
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