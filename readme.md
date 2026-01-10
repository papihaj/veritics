# Diligence Pharma

AI-powered biotech diligence platform (prototype stage).


## Project Structure

```
diligence-copilot/
├── app/                  # Backend (FastAPI)
│   ├── api/              # API routes
│   ├── extraction/       # Extraction logic
│   ├── intelligence/     # LLM-related code
│   ├── models/           # ML / vector models
│   ├── db/               # Database schema and setup
│   └── config.py         # Config
├── data/                 # Local data
│   ├── uploads/          # Uploaded docs (gitignored)
│   └── sample_docs/      # Example documents
├── frontend/             # React app (to be created)
├── tests/                # Unit tests
├── requirements.txt      # Python dependencies
├── .env.template         # Config template
├── .gitignore
└── README.md
```

## Setup Backend (FastAPI)

### Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate   
# venv\Scripts\activate   
```

### Install dependencies:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Run the API server:

```bash
uvicorn app.api.main:app --reload
```

### Verify the installation

Visit http://127.0.0.1:8000/health. You should receive:

```json
{"status":"ok"}
```

## Environment Variables

Copy `.env.template` to `.env` and edit as necessary:

```bash
cp .env.template .env
```

Currently supported variables:

- `LLM_PROVIDER`: Set to `local`
- `LLM_MODEL`: e.g., `llama3.1`

## Workflow

- **Main Branch**: Stable, production-ready code.
- **Feature Branches**: Create a new branch for every feature or bug fix.
- **Pull Requests**: Commit and push to your branch, then open a PR for review.
- **Separation of Concerns**: Backend (`app/`) and frontend (`frontend/`) reside in separate directories.

## Notes

- **Privacy**: All LLM processing is handled locally.
- **Database**: Uses SQLite (`data/diligence.db`) for simplicity and portability - change after? 
- **Storage**: The `data/uploads` directory contains fake/sample data for development. -- Have uploaded docs here: https://drive.google.com/drive/folders/1OSQZ9RLVYu-J_eMx6D0bszAKp9QRHmps?usp=sharing 

## Next Steps

1. Scaffold the React frontend in the `/frontend` directory.
2. Implement the document upload API endpoint in FastAPI.
3. Establish the connection: Frontend → Backend → Local LLM.
