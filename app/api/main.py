from fastapi import FastAPI

app = FastAPI(title="Diligence Blank API")


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "API is running"}


@app.get("/health")
async def health():
    """Health status endpoint."""
    return {"status": "ok"}
