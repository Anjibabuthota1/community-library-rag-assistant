from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .src.ingest import load_policy_chunks
from .src.rag import PolicyRAG


BASE_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BASE_DIR / "data" / "community_library_policy_document.pdf"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


app = FastAPI(title="Community Library Policy Assistant")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag: PolicyRAG | None = None


def create_rag() -> PolicyRAG:
    global rag
    if rag is None:
        if not PDF_PATH.exists():
            raise RuntimeError(f"Policy PDF not found: {PDF_PATH}")
        chunks = load_policy_chunks(PDF_PATH)
        rag = PolicyRAG(PDF_PATH, chunks)
    return rag


@app.get("/api/health")
def health():
    try:
        create_rag()
        return {"status": "ok", "provider": "gemini"}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@app.post("/api/ask")
def ask(request: QuestionRequest):
    try:
        result = create_rag().ask(request.question)
        return {
            "answer": result.answer,
            "sources": result.sources,
            "mode": result.mode,
            "detail": result.detail,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
