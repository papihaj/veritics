# Diligence Pharma

AI-powered biotech diligence platform (prototype stage).

## Quick Start

Run all servers in **separate terminals**:

```bash
# Terminal 1 - Ollama (LLM server)
# ollama serve
# Runs on http://localhost:11434
# First time? Run: ollama pull llama3.1

# Terminal 2 - Backend (from project root)
source venv/bin/activate
uvicorn app.api.main:app --reload
# Runs on http://localhost:8000

# Terminal 3 - Frontend
cd frontend
npm run dev
# Runs on http://localhost:8080
```

Open http://localhost:8080 in your browser.

> **Note**: Ollama is required when `LLM_PROVIDER=local` (default). Alternatively, set `LLM_PROVIDER=huggingface` in `.env` to use HuggingFace Inference API instead (no local LLM server needed).

## Project Structure

```
pharma-diligence/
├── app/                  # Backend (FastAPI)
│   ├── api/main.py       # All API routes
│   ├── intelligence/     # LLM-related code (placeholder)
│   ├── models/           # ML / vector models (placeholder)
│   ├── db/               # Database schema
│   └── config.py         # Config
├── frontend/             # React app (Vite + TypeScript)
│   ├── src/
│   │   ├── pages/        # Route pages
│   │   ├── components/   # UI components
│   │   ├── hooks/        # Custom hooks
│   │   ├── lib/api.ts    # API client
│   │   └── context/      # Auth context
│   └── package.json
├── data/                 # Local data (gitignored)
├── requirements.txt      # Python dependencies
└── .env                  # Environment variables
```

## Backend Setup (FastAPI)

### 1. Create virtual environment

```bash
python3 -m venv venv
source venv/bin/activate   # Mac/Linux
# venv\Scripts\activate    # Windows
```

### 2. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Run the server

```bash
uvicorn app.api.main:app --reload
```

### 4. Verify

Visit http://localhost:8000/health - should return `{"status":"ok"}`

## Frontend Setup (React)

### 1. Install dependencies

```bash
cd frontend
npm install
```

### 2. Run dev server

```bash
npm run dev
```

### 3. Verify

Visit http://localhost:8080

## API Endpoints

### Auth

- `POST /signup` - Create account
- `POST /login` - Login, returns JWT token

### Files

- `POST /upload` - Upload file to S3 (requires auth)
- `GET /files` - List user's files (requires auth)

### Diligence Data (placeholders)

- `GET /projects` - List projects
- `GET /projects/{id}/key_findings` - Key insights
- `GET /projects/{id}/risks` - Risk analysis
- `GET /projects/{id}/molecule` - Molecule data
- `GET /projects/{id}/clinical_highlights` - Clinical data
- `GET /projects/{id}/strategic_highlights` - Strategic analysis
- `GET /projects/{id}/market_potential` - Market analysis
- `GET /projects/{id}/assets` - Asset hub sections
- `GET /projects/{id}/metrics` - Diligence scores
- `GET /projects/{id}/team_questions` - Team Q&A
- `POST /projects/{id}/ask` - AI Q&A

## Environment Variables

Copy `.env.template` to `.env`:

```bash
cp .env.template .env
```

Required:

- `DATABASE_URL` - **Recommended in production** (Render Postgres). If omitted, app uses local SQLite file
- `SUPABASE_URL` - Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service key
- `AWS_ACCESS_KEY_ID` - AWS credentials
- `AWS_SECRET_ACCESS_KEY` - AWS credentials
- `AWS_REGION` - AWS region
- `AWS_BUCKET_NAME` - S3 bucket name
- `HUGGINGFACE_API_TOKEN` - HuggingFace token

Frontend (Vercel):

- `VITE_API_BASE_URL` - Render backend URL (example: `https://your-api.onrender.com`)

### Production Note (Render)

- Local and deployed environments use different databases.
- SQLite on Render can lose data on restart/redeploy.
- For persistent project/file data in production, set `DATABASE_URL` to Render Postgres.

## Tech Stack

- **Backend**: FastAPI + Supabase + AWS S3
- **Frontend**: React 18 + Vite + TypeScript + Tailwind + shadcn/ui
- **Auth**: Supabase Auth
- **Storage**: AWS S3
- **Vector Database**: Pinecone (serverless)
- **LLM**: HuggingFace Inference API / Ollama
