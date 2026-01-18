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
    allow_origins=[
        "http://localhost:8080",     # Vite dev server
        "http://localhost:5173",     # Alternative Vite port
        "http://127.0.0.1:8080",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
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