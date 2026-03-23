# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Veritics is an AI-powered biotech diligence platform for document analysis and extraction. Currently in prototype stage.

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Frontend**: React 18 + Vite + TypeScript + Tailwind CSS + shadcn/ui
- **Auth**: Supabase
- **Storage**: AWS S3
- **Vector Database**: Pinecone (serverless)
- **LLM**: Hugging Face Inference API (with local processing option)

## Commands

### Backend

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run server (from project root)
uvicorn app.api.main:app --reload

# Run tests
pytest tests/
```

### Frontend

```bash
cd frontend

npm install
npm run dev          # Dev server on port 8080
npm run build        # Production build
npm run lint         # ESLint
npm run test         # Run Vitest once
npm run test:watch   # Vitest watch mode
```

## Architecture

### Directory Structure

```
app/                            # FastAPI backend
├── api/
│   ├── main.py                 # Entry point: app creation, CORS, router registration
│   ├── deps.py                 # Shared dependencies: get_db, re-exports get_current_user
│   └── endpoints/              # Route handlers, split by domain
│       ├── auth.py             # POST /signup, POST /login
│       ├── projects.py         # Project CRUD, file upload/status/delete, RAG analysis routes
│       └── files.py            # Legacy upload/list, vector search, chunk retrieval
├── core/
│   ├── config.py               # All env config: paths, AWS, Supabase, LLM, embeddings, Pinecone
│   └── security.py             # Supabase client singleton, HTTPBearer scheme, get_current_user
├── services/                   # Business logic – no FastAPI imports
│   ├── s3_service.py           # Boto3 upload / delete wrappers
│   ├── project_service.py      # Project & ProjectFile DB operations
│   └── rag_service.py          # Vector search + LLM extraction (molecule, risks, clinical, etc.)
├── schemas/                    # Pydantic request/response models
│   └── __init__.py             # AuthRequest, ProjectCreate, SearchRequest, ChunkResponse, etc.
├── db/
│   └── schema.py               # SQLAlchemy models, engine, SessionLocal
├── extraction/                 # Document processing pipeline
│   ├── pipeline.py             # Orchestrator: S3 download → Docling → chunk → embed → store → LLM
│   ├── vectorizer.py           # Sentence-Transformers embedding wrapper
│   ├── document_builder.py     # Docling output → structured doc
│   ├── schema_models.py        # Dataclasses for parsed document structure
│   ├── docling_ingest.py       # Standalone ingestion helper
│   └── chunk/
│       └── chunker.py          # Recursive chunking with section hierarchy & key-finding detection
├── intelligence/
│   └── llm_client.py           # BaseLLMClient ABC, OllamaClient, HuggingFaceClient, RAG prompts
├── models/
│   ├── chroma_client.py        # ChromaDB client (legacy, deprecated)
│   └── pinecone_client.py      # Pinecone vector database client with namespace support
└── scripts/
    └── ingest_chunks.py        # CLI script: load JSON chunks → vectorize → store in Pinecone

frontend/src/
├── components/
│   ├── ui/                     # shadcn components
│   └── layout/                 # AppLayout, Sidebar, TopBar
├── pages/                      # Route pages (Index, Login, MyFiles, etc.)
├── context/AuthContext.tsx     # Auth state management
├── hooks/                      # useFiles, useAuth, useMobile
└── lib/api.ts                  # API client wrapper

data/
├── uploads/                    # Document storage (gitignored)
├── chroma/                     # ChromaDB vector store (legacy, deprecated)
└── diligence.db                # SQLite database (gitignored)
```

### Key Patterns

- **Layered backend**: `endpoints/ → services/ → db/schema`. Endpoint handlers are thin; business logic lives in `services/`. Services own their own DB sessions and do not import FastAPI.
- **Config centralised**: Everything reads from `app/core/config.py`. `.env` is loaded once at import time. AWS, Supabase, LLM, embedding, and Pinecone settings all live here.
- **Auth flow**: `core/security.py` holds the Supabase client and the `get_current_user` dependency. Endpoints declare `Depends(get_current_user)`; no endpoint touches Supabase directly.
- **RAG pattern**: `rag_service.py` runs multiple semantic queries via Pinecone, deduplicates, reranks via cross-encoder (`intelligence/reranker.py`), builds a structured LLM context string (text chunks then tables), calls the LLM, and returns structured data. Endpoints that have pre-extracted `ProjectInsight` rows return those first; the RAG path is a fallback for older projects.
- **Namespace isolation**: Pinecone uses per-project namespaces (`project_{project_id}`) for data isolation and efficient deletion. All vector operations include namespace parameter.
- **Background processing**: File uploads trigger `process_document_async` (via FastAPI `BackgroundTasks`), which runs the full extraction pipeline defined in `extraction/pipeline.py`.
- **Frontend routing**: Protected routes wrap authenticated pages via `ProtectedRoute` component
- **State management**: React Context for auth + TanStack Query for server state
- **API communication**: Centralized in `frontend/src/lib/api.ts` with Bearer token auth

### API Endpoints

**Auth** (`endpoints/auth.py`)

- `POST /signup` - Create user account
- `POST /login` - Login, returns Bearer token

**Legacy files** (`endpoints/files.py`)

- `POST /upload` - Upload document to S3, track in Supabase
- `GET /files` - List current user's files

**Projects – CRUD** (`endpoints/projects.py`)

- `POST /projects` - Create a project
- `GET /projects` - List user's projects (includes file counts)
- `GET /projects/{id}` - Get project with its files

**Projects – file management**

- `POST /projects/{id}/files` - Upload file to project, starts background processing
- `GET /projects/{id}/files/{file_id}/status` - Poll processing status (includes chunk count when done)
- `DELETE /projects/{id}/files/{file_id}` - Delete file from S3, Pinecone namespace, and SQLite

**Projects – analysis (RAG-backed)**

- `GET /projects/{id}/molecule` - Drug/molecule extraction
- `GET /projects/{id}/clinical_highlights` - Clinical trial highlights
- `GET /projects/{id}/strategic_highlights` - Strategic business insights
- `GET /projects/{id}/risks` - Risk analysis
- `GET /projects/{id}/key_findings` - Key findings from processed chunks
- `GET /projects/{id}/assets` - Asset hub: all categories grouped

**Projects – stubs (TODO)**

- `GET /projects/{id}/market_potential`
- `GET /projects/{id}/metrics`
- `GET /projects/{id}/team_questions`
- `POST /projects/{id}/ask`

**Vector / chunk inspection** (`endpoints/files.py` - legacy endpoints)

- `POST /search/vectors` - Semantic search across all namespaces with optional chunk-type filter
- `GET /chunks` - Paginated chunk listing with optional type filter
- `GET /chunks/{chunk_id}` - Single chunk detail
- `GET /vector-stats` - Chunk counts by type + Pinecone vector count

**Health**

- `GET /` - API running check
- `GET /health` - Health status

### Database Schema

All models defined in `db/schema.py`, backed by SQLite (`data/diligence.db`):

- **Project**: id, user_id, name, description, created_at, updated_at
- **ProjectFile**: id, project_id (FK→projects), document_id (FK→documents), filename, s3_key, status (pending/processing/completed/failed), error_message, uploaded_at, processed_at
- **Document**: id, filename, filepath, doc_type, category, upload_time, page_count, status
- **Chunk**: id, document_id (FK→documents), project_id (FK→projects), chunk_index, chunk_type (text/table/key_finding), content, chunk_metadata (JSON), is_key_finding, chroma_id (Pinecone vector ID), embedding_model, created_at
- **ProjectInsight**: id, project_id (FK→projects), category (clinical/regulatory/manufacturing/ip/commercial/strategic/risk/molecule), insight_type, title, content, importance (high/medium/low), extra_data (JSON), created_at, updated_at
- **Extraction**: id, document*id, section, data (JSON), citations (JSON), extracted_at *(legacy)\_
- **Supabase `files` table** (remote): user_id, filename, s3_key

## Environment Variables

Copy `.env.template` to `.env`. All variables are read centrally in `app/core/config.py`.

**Auth**

- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`

**S3 storage**

- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `AWS_BUCKET_NAME`

**LLM**

- `HUGGINGFACE_API_TOKEN` - HuggingFace Inference API token
- `LLM_PROVIDER` - `local` (Ollama) or `huggingface` (default: `local`)
- `LLM_MODEL` - Model name for Ollama (default: `llama3.1`)

**Embeddings**

- `EMBEDDING_PROVIDER` - `huggingface` (default), `openai`, or `local`
- `EMBEDDING_MODEL` - Sentence-Transformers model (default: `BAAI/bge-base-en-v1.5`)

**Pinecone**

- `PINECONE_API_KEY` - Pinecone API key (required)
- `PINECONE_INDEX_NAME` - Index name (default: `pharma-chunks`)
- `PINECONE_CLOUD` - Cloud provider: `aws`, `gcp`, or `azure` (default: `aws`)
- `PINECONE_REGION` - Serverless region (default: `us-east-1`)

## Development Notes

- Frontend dev server proxies `/api` to FastAPI at localhost:8000
- CORS configured for localhost:8080 and localhost:5173
- Path alias: `@/*` maps to `frontend/src/*`
- **Pinecone setup**: Create serverless index with dimensions=768, metric='cosine' before running. See `.env.template` for required configuration.
- **Namespace strategy**: Each project gets its own Pinecone namespace (`project_{project_id}`) for isolation and efficient cleanup
- `extraction/pipeline.py` manages its own S3 client for background document processing — it is independent of `services/s3_service.py` which serves the API layer
- `intelligence/llm_client.py` exports both the LLM client factory (`get_llm_client`) and all extraction prompt templates; `rag_service.py` and `pipeline.py` both import from here
- `ProjectInsight` rows are written during background processing; the analysis endpoints return them directly when available and fall back to on-demand RAG extraction otherwise
- **Legacy ChromaDB support**: `chroma_client.py` remains for backward compatibility but is deprecated. All new code uses `pinecone_client.py`.

## gstack

Use the `/browse` skill from gstack for all web browsing. Never use `mcp__claude-in-chrome__*` tools.

Available skills:

- `/plan-ceo-review` - CEO-level review of a plan
- `/plan-eng-review` - Engineering review of a plan
- `/review` - Code review
- `/ship` - Ship a feature end-to-end
- `/browse` - Web browsing (use this instead of any chrome MCP tools)
- `/retro` - Retrospective

## Incident Postmortems

### 2026-03-12: "Vectorization failed" on PDF upload

**Root cause**: `.env` used lowercase `pinecone_api_key` but `config.py` reads `PINECONE_API_KEY` (uppercase). `os.getenv()` is case-sensitive, so the API key was always `None`, causing `PineconeClient.__init__` to immediately raise `ValueError: PINECONE_API_KEY is required.`

**Secondary blocker (would have surfaced after fixing #1)**: `.env` had `EMBEDDING_MODEL=all-MiniLM-L6-v2` (produces 384-dim vectors) while the Pinecone index was created with 768 dimensions. This would cause every upsert to fail with a dimension mismatch.

**Fix**: Updated `.env` — `pinecone_api_key` → `PINECONE_API_KEY`, `all-MiniLM-L6-v2` → `BAAI/bge-base-en-v1.5`.

**Watch out for**: All env vars in `.env` must exactly match the uppercase names in `config.py`. The embedding model set in `EMBEDDING_MODEL` must match the dimensionality of the Pinecone index (currently 768 = `BAAI/bge-base-en-v1.5`). Switching models requires recreating the index.
