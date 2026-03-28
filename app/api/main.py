import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.api.endpoints import auth, files, projects

# Reduce noise from httpx (Supabase auth requests)
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="Diligence Blank API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "API is running"}


@app.head("/")
async def root_head():
    """HEAD probe endpoint for platform health checks."""
    return Response(status_code=200)


@app.get("/health")
async def health():
    """Health status endpoint."""
    return {"status": "ok"}


@app.head("/health")
async def health_head():
    """HEAD health probe endpoint for platform checks."""
    return Response(status_code=200)


app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(files.router)
