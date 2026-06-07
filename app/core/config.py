import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "diligence.db"

load_dotenv(BASE_DIR / ".env")

# Auth
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)
    logging.getLogger(__name__).warning(
        "SECRET_KEY not set — using a random key. Tokens will expire on server restart. "
        "Set SECRET_KEY in .env for persistence."
    )

# LLM Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "local")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2")

# Embedding Configuration
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "huggingface")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
EMBEDDING_DIMENSION = 768

# ChromaDB (local vector store)
CHROMA_DIR = DATA_DIR / "chroma"
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "pharma_chunks_bge")

# Source credibility configuration (for competitive/market analysis)
DEFAULT_CREDIBLE_SOURCES = [
    "fda.gov",
    "ema.europa.eu",
    "clinicaltrials.gov",
    "nih.gov",
    "who.int",
    "pubmed",
    "nejm",
    "thelancet",
    "jama",
    "iqvia",
    "evaluate",
    "globaldata",
    "statista",
    "frost",
    "clarivate",
]
CREDIBLE_SOURCES = [
    s.strip().lower()
    for s in os.getenv("CREDIBLE_SOURCES", ",".join(DEFAULT_CREDIBLE_SOURCES)).split(",")
    if s.strip()
]
ALLOW_UNVERIFIED_COMPETITIVE_SOURCES = (
    os.getenv("ALLOW_UNVERIFIED_COMPETITIVE_SOURCES", "false").lower() == "true"
)
