import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "diligence.db")))
DATABASE_URL = os.getenv("DATABASE_URL")

# Ensure local directories exist when using file-based storage.
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# LLM Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "local")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.1")

# Embedding Configuration
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "huggingface")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
EMBEDDING_DIMENSION = 768

# Chroma Configuration (legacy - being replaced by Pinecone)
CHROMA_DIR = DATA_DIR / "chroma"
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "pharma_chunks_bge")

# Pinecone Configuration
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "pharma-chunks")
PINECONE_CLOUD = os.getenv("PINECONE_CLOUD", "aws")
PINECONE_REGION = os.getenv("PINECONE_REGION", "us-east-1")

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

# AWS S3 Configuration
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION")
AWS_BUCKET_NAME = os.getenv("AWS_BUCKET_NAME")

# Supabase Configuration
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
