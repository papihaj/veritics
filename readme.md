# Veritics

AI-powered biotech diligence platform. Upload PDFs and get structured extraction of molecule data, clinical highlights, risks, and key findings — runs entirely on your machine, no cloud accounts required.

## Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | 3.11+ | [python.org](https://www.python.org/downloads/) |
| Node.js | 18+ | [nodejs.org](https://nodejs.org/) |
| Ollama | latest | [ollama.com](https://ollama.com) |

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/pharma-diligence-2.git
cd pharma-diligence-2
```

### 2. Pull the LLM model (one-time, ~2 GB download)

```bash
ollama pull llama3.2
```

### 3. Start Ollama

Open a terminal and leave it running:

```bash
ollama serve
```

### 4. Set up the backend

In a new terminal, from the project root:

```bash
python3 -m venv venv

# macOS/Linux:
source venv/bin/activate
# Windows:
# venv\Scripts\activate

pip install -r requirements.txt
cp .env.template .env
uvicorn app.api.main:app --reload
```

The API will be running at **http://localhost:8000**

> **First run note:** Installing `docling` pulls several ML models (~1–2 GB total). This happens once during `pip install` or on first use. Subsequent starts are fast.

### 5. Set up the frontend

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

The app will be running at **http://localhost:8080**

---

Open **http://localhost:8080**, create an account, and start uploading PDFs.

> **First document note:** The first PDF you process will be slower (~1–2 min) as embedding models are downloaded and cached locally. After that, processing is much faster.

---

## Environment Variables

Copy `.env.template` to `.env`. Everything has sensible defaults — you don't need to change anything to get started.

| Variable | Default | Purpose |
|----------|---------|---------|
| `SECRET_KEY` | auto-generated | JWT signing key. Set a fixed value if you want sessions to survive server restarts. |
| `LLM_PROVIDER` | `local` | `local` uses Ollama. `huggingface` uses HuggingFace Inference API. |
| `LLM_MODEL` | `llama3.2` | Ollama model name. Any model you've pulled via `ollama pull` works. |
| `HUGGINGFACE_API_TOKEN` | — | Only required if `LLM_PROVIDER=huggingface`. |
| `EMBEDDING_MODEL` | `BAAI/bge-base-en-v1.5` | Sentence-Transformers model used for vector search. |

---

## Troubleshooting

**`ollama: command not found`**
Install Ollama from [ollama.com](https://ollama.com) and make sure it's in your PATH.

**`Connection refused` on the backend**
Make sure `uvicorn` is running (`uvicorn app.api.main:app --reload`) and Ollama is running (`ollama serve`) in separate terminals.

**PDF processing stays "pending" or "failed"**
Check the terminal running `uvicorn` for error output. Common causes:
- Ollama isn't running — start it with `ollama serve`
- The model wasn't pulled — run `ollama pull llama3.2`
- Not enough RAM — try a smaller model like `ollama pull llama3.2:1b` and set `LLM_MODEL=llama3.2:1b` in `.env`

**Port already in use**
If port 8000 or 8080 is taken, run the backend on a different port:
```bash
uvicorn app.api.main:app --reload --port 8001
```
Then update `frontend/.env` (create it if it doesn't exist):
```
VITE_API_BASE_URL=http://localhost:8001
```

---

## Stack

- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Frontend**: React 18 + Vite + TypeScript + Tailwind CSS + shadcn/ui
- **Auth**: Local JWT (PyJWT + bcrypt)
- **Storage**: Local filesystem (`data/uploads/`)
- **Vector Database**: ChromaDB (local, `data/chroma/`)
- **LLM**: Ollama (default) or HuggingFace Inference API
- **Embeddings**: Sentence-Transformers (`BAAI/bge-base-en-v1.5`)
- **Document parsing**: Docling

---

## How it works

```
Upload PDF
  │
  ▼
POST /projects/{id}/files
  │
  ├─ Save to data/uploads/
  │
  └─ Background task:
       ├─ Docling: parse PDF → structured text + tables
       ├─ Chunker: split into sections with hierarchy
       ├─ Embedder: Sentence-Transformers → 768-dim vectors
       ├─ ChromaDB: store vectors for semantic search
       ├─ Ollama: extract molecule/clinical/risk insights
       └─ SQLite: store ProjectInsight rows

Analysis endpoints (e.g. GET /projects/{id}/molecule)
  │
  └─ Return cached ProjectInsight rows (fast)
       └─ Fallback: on-demand RAG if not yet extracted
```

---

## Running Tests

```bash
# Backend
pytest tests/

# Frontend
cd frontend
npm run test
npm run lint
```

---

## API Reference

**Auth**
- `POST /signup` — create account
- `POST /login` — returns JWT
- `POST /refresh` — refresh token

**Projects**
- `POST /projects` — create project
- `GET /projects` — list projects
- `GET /projects/{id}` — project + files
- `DELETE /projects/{id}` — delete project

**Files**
- `POST /projects/{id}/files` — upload + start background processing
- `GET /projects/{id}/files/{fid}/status` — poll processing status
- `DELETE /projects/{id}/files/{fid}` — delete file

**Analysis** *(available after processing completes)*
- `GET /projects/{id}/molecule` — drug/molecule extraction
- `GET /projects/{id}/clinical_highlights` — clinical trial data
- `GET /projects/{id}/strategic_highlights` — business insights
- `GET /projects/{id}/risks` — risk analysis
- `GET /projects/{id}/key_findings` — key findings
- `GET /projects/{id}/assets` — all categories grouped
- `POST /projects/{id}/ask` — AI Q&A
