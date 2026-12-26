# Community Library Policy RAG

A local-first retrieval-augmented generation application for the Community Library
policy PDF.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
mkdir data
Copy-Item community_library_policy_document.pdf data\
```

## Run

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend
npm.cmd install
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --reload
```

Open `http://localhost:8000`.

For React hot reload during development, run the API and frontend in separate terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --reload
cd frontend
npm.cmd run dev
```

Open `http://localhost:5173`.

## Answer providers

The app uses Gemini embeddings and a persistent local Chroma vector database to
retrieve relevant policy sections, then uses Gemini to generate the answer.

The first run creates embeddings for the document and stores them in `chroma_db/`.
Later runs reuse those stored vectors.

Copy `.env.example` to `.env` for optional provider configuration. The backend loads
environment variables from the project root automatically. An easy PowerShell
alternative is:

```powershell
$env:GEMINI_API_KEY="..."
$env:GEMINI_MODEL="gemini-3.5-flash-lite"
```

## Evaluate

```powershell
python -m backend.evaluate
```
