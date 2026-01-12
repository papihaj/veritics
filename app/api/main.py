from fastapi import FastAPI, UploadFile, HTTPException
import boto3
import os
from dotenv import load_dotenv
from pathlib import Path

env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(env_path)

s3_client = boto3.client(
    "s3",
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name=os.getenv("AWS_REGION"),
)

BUCKET_NAME = os.getenv("AWS_BUCKET_NAME")


app = FastAPI(title="Diligence Blank API")

@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "API is running"}


@app.get("/health")
async def health():
    """Health status endpoint."""
    return {"status": "ok"}


@app.post("/upload")
async def upload_file(file: UploadFile):
    """Upload a document to S3."""
    
    # Read the file content
    file_content = await file.read()
    
    # Upload to S3
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key=file.filename,  # This becomes the file name in S3
        Body=file_content,
    )
    
    return {"filename": file.filename, "status": "uploaded"}