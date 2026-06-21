# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Veritics is an AI-powered biotech diligence platform for document analysis and extraction. Currently in prototype stage.

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Frontend**: React 18 + Vite + TypeScript + Tailwind CSS + shadcn/ui
- **Auth**: Local JWT (PyJWT) — no external auth service
- **Storage**: Local filesystem (`data/uploads/`) — no cloud storage
- **Vector Database**: ChromaDB (local persistent) — `models/chroma_client.py`
- **LLM**: Ollama (local, default) or Hugging Face Inference API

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
│   ├── config.py               # All env config: paths, upload dir, LLM, embeddings, ChromaDB
│   └── security.py             # Local JWT auth: create_access_token, HTTPBearer, get_current_user
├── services/                   # Business logic – no FastAPI imports
│   ├── s3_service.py           # Local file upload / delete / stream (replaces S3 in local stack)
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
│   └── chroma_client.py        # ChromaDB client — the active vector store (local persistent)
└── scripts/
    └── ingest_chunks.py        # CLI script: load JSON chunks → vectorize → store in ChromaDB

frontend/src/
├── components/
│   ├── ui/                     # shadcn components
│   └── layout/                 # AppLayout, Sidebar, TopBar
├── pages/                      # Route pages (Index, Login, MyFiles, etc.)
├── context/AuthContext.tsx     # Auth state management
├── hooks/                      # useFiles, useAuth, useMobile
└── lib/api.ts                  # API client wrapper

data/
├── uploads/                    # Document storage — local filesystem (gitignored)
├── chroma/                     # ChromaDB vector store — active (gitignored)
└── diligence.db                # SQLite database (gitignored)
```

### Key Patterns

- **Layered backend**: `endpoints/ → services/ → db/schema`. Endpoint handlers are thin; business logic lives in `services/`. Services own their own DB sessions and do not import FastAPI.
- **Config centralised**: Everything reads from `app/core/config.py`. `.env` is loaded once at import time. LLM, embedding, and ChromaDB settings all live here.
- **Auth flow**: `core/security.py` issues and validates local JWTs (PyJWT, HS256). `SECRET_KEY` from `.env` is the signing secret. Endpoints declare `Depends(get_current_user)`; tokens expire after 7 days.
- **RAG pattern**: `rag_service.py` runs multiple semantic queries via ChromaDB, deduplicates, reranks via cross-encoder (`intelligence/reranker.py`), builds a structured LLM context string (text chunks then tables), calls the LLM, and returns structured data. Endpoints that have pre-extracted `ProjectInsight` rows return those first; the RAG path is a fallback.
- **Vector isolation**: ChromaDB uses a single shared collection; project isolation is enforced via `where={"project_id": str(project_id)}` metadata filter on every search. The `namespace` parameter accepted by `chroma_client` methods is interface-compatible with Pinecone but is not used for routing in ChromaDB — do not rely on it for isolation.
- **Background processing**: File uploads trigger `process_document_async` (via FastAPI `BackgroundTasks`), which runs the full extraction pipeline defined in `extraction/pipeline.py`.
- **Frontend routing**: Protected routes wrap authenticated pages via `ProtectedRoute` component
- **State management**: React Context for auth + TanStack Query for server state
- **API communication**: Centralized in `frontend/src/lib/api.ts` with Bearer token auth

### API Endpoints

**Auth** (`endpoints/auth.py`)

- `POST /signup` - Create user account
- `POST /login` - Login, returns Bearer token

**Legacy files** (`endpoints/files.py`)

- `POST /upload` - Upload document to local storage
- `GET /files` - List current user's files

**Projects – CRUD** (`endpoints/projects.py`)

- `POST /projects` - Create a project
- `GET /projects` - List user's projects (includes file counts)
- `GET /projects/{id}` - Get project with its files

**Projects – file management**

- `POST /projects/{id}/files` - Upload file to project, starts background processing
- `GET /projects/{id}/files/{file_id}/status` - Poll processing status (includes chunk count when done)
- `DELETE /projects/{id}/files/{file_id}` - Delete file from local storage, ChromaDB, and SQLite

**Projects – analysis (RAG-backed)**

- `GET /projects/{id}/molecule` - Drug/molecule extraction
- `GET /projects/{id}/clinical_highlights` - Clinical trial highlights
- `GET /projects/{id}/strategic_highlights` - Strategic business insights
- `GET /projects/{id}/risks` - Risk analysis
- `GET /projects/{id}/key_findings` - Key findings from processed chunks
- `GET /projects/{id}/assets` - Asset hub: all categories grouped

**Projects – stubs (TODO)**

- `GET /projects/{id}/market_potential`
- `GET /projects/{id}/metrics` — orphaned stub, not called by frontend (frontend uses `/decision_metrics`)
- `GET /projects/{id}/team_questions`

**Vector / chunk inspection** (`endpoints/files.py` - legacy endpoints)

- `POST /search/vectors` - Semantic search across all namespaces with optional chunk-type filter
- `GET /chunks` - Paginated chunk listing with optional type filter
- `GET /chunks/{chunk_id}` - Single chunk detail
- `GET /vector-stats` - Chunk counts by type + ChromaDB vector count

**Health**

- `GET /` - API running check
- `GET /health` - Health status

### Database Schema

All models defined in `db/schema.py`, backed by SQLite (`data/diligence.db`):

- **Project**: id, user_id, name, description, created_at, updated_at
- **ProjectFile**: id, project_id (FK→projects), document_id (FK→documents), filename, s3_key, status (pending/processing/completed/failed), error_message, uploaded_at, processed_at
- **Document**: id, filename, filepath, doc_type, category, upload_time, page_count, status
- **Chunk**: id, document_id (FK→documents), project_id (FK→projects), chunk_index, chunk_type (text/table/key_finding), content, chunk_metadata (JSON), is_key_finding, chroma_id (ChromaDB vector ID), embedding_model, created_at
- **ProjectInsight**: id, project_id (FK→projects), category (clinical/regulatory/manufacturing/ip/commercial/strategic/risk/molecule), insight_type, title, content, importance (high/medium/low), extra_data (JSON), created_at, updated_at
- **Extraction**: id, document_id, section, data (JSON), citations (JSON), extracted_at *(legacy)*

## Environment Variables

Copy `.env.template` to `.env`. All variables are read centrally in `app/core/config.py`.

**Auth**

- `SECRET_KEY` - JWT signing secret (required; generate with `openssl rand -hex 32`)

**LLM**

- `LLM_PROVIDER` - `local` (Ollama) or `huggingface` (default: `local`)
- `LLM_MODEL` - Model name for Ollama (default: `llama3.1`)
- `HUGGINGFACE_API_TOKEN` - Required only when `LLM_PROVIDER=huggingface`

**Embeddings**

- `EMBEDDING_PROVIDER` - `huggingface` (default), `openai`, or `local`
- `EMBEDDING_MODEL` - Sentence-Transformers model (default: `BAAI/bge-base-en-v1.5`)

**Storage (local)**

- `UPLOAD_DIR` - Local path for uploaded documents (default: `data/uploads`)
- `CHROMA_DIR` - Local path for ChromaDB persistence (default: `data/chroma`)

## Development Notes

- Frontend dev server proxies `/api` to FastAPI at localhost:8000
- CORS configured for localhost:8080 and localhost:5173
- Path alias: `@/*` maps to `frontend/src/*`
- **No cloud dependencies**: the entire stack runs locally — no AWS, Supabase, or Pinecone accounts needed
- **ChromaDB isolation**: all projects share one ChromaDB collection; per-project isolation is via `where={"project_id": str(project_id)}` on every query. The `namespace` param in client methods is a no-op in ChromaDB (kept for interface compatibility only).
- `extraction/pipeline.py` uses `services/s3_service.py` for file I/O (local filesystem); the same service is used by the API layer
- `intelligence/llm_client.py` exports both the LLM client factory (`get_llm_client`) and all extraction prompt templates; `rag_service.py` and `pipeline.py` both import from here
- `ProjectInsight` rows are written during background processing; the analysis endpoints return them directly when available and fall back to on-demand RAG extraction otherwise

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

### 2026-03-12: "Vectorization failed" on PDF upload *(historical — Pinecone era, stack since migrated)*

**Root cause**: `.env` used lowercase `pinecone_api_key` but `config.py` reads `PINECONE_API_KEY` (uppercase). `os.getenv()` is case-sensitive.

**Watch out for (still applies to ChromaDB stack)**: All env vars in `.env` must exactly match the uppercase names in `config.py`. The `EMBEDDING_MODEL` must stay consistent — ChromaDB stores vectors at a fixed dimensionality; switching models requires wiping `data/chroma/` and re-ingesting all documents.
