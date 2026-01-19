# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Pharma Diligence (Diligence Copilot) is an AI-powered biotech diligence platform for document analysis and extraction. Currently in prototype stage.

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Frontend**: React 18 + Vite + TypeScript + Tailwind CSS + shadcn/ui
- **Auth**: Supabase
- **Storage**: AWS S3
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
app/                      # FastAPI backend
├── api/main.py          # Main app, all routes, auth middleware
├── db/schema.py         # SQLAlchemy models (Document, Extraction)
├── config.py            # Config: paths, LLM settings
├── intelligence/        # LLM logic (placeholder)
└── models/              # ML/vector models (placeholder)

frontend/src/
├── components/
│   ├── ui/              # shadcn components
│   └── layout/          # AppLayout, Sidebar, TopBar
├── pages/               # Route pages (Index, Login, MyFiles, etc.)
├── context/AuthContext.tsx  # Auth state management
├── hooks/               # useFiles, useAuth, useMobile
└── lib/api.ts           # API client wrapper

data/
├── uploads/             # Document storage (gitignored)
└── diligence.db         # SQLite database (gitignored)
```

### Key Patterns

- **Frontend routing**: Protected routes wrap authenticated pages via `ProtectedRoute` component
- **State management**: React Context for auth + TanStack Query for server state
- **API communication**: Centralized in `frontend/src/lib/api.ts` with Bearer token auth
- **Backend auth**: FastAPI Depends() for JWT validation via Supabase

### API Endpoints

- `POST /signup`, `POST /login` - Authentication
- `POST /upload` - Upload document to S3 (requires auth)
- `GET /files` - List user's files (requires auth)
- `GET /health` - Health check

### Database Schema

- **Documents**: id, filename, filepath, doc_type, category, upload_time, page_count, status
- **Extractions**: id, document_id, section, data (JSON), citations (JSON), extracted_at
- **Supabase files table**: user_id, filename, s3_key

## Environment Variables

Copy `.env.template` to `.env`. Required variables:

- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` - Auth
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `AWS_BUCKET_NAME` - S3 storage
- `HUGGINGFACE_API_TOKEN` - LLM inference
- `LLM_PROVIDER`, `LLM_MODEL` - Local LLM config (optional)

## Development Notes

- Frontend dev server proxies `/api` to FastAPI at localhost:8000
- CORS configured for localhost:8080 and localhost:5173
- Path alias: `@/*` maps to `frontend/src/*`
- The `intelligence/` and `models/` directories are placeholders for future LLM pipeline
