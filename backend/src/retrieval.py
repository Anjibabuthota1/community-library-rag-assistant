from __future__ import annotations

import os
from pathlib import Path
from typing import Sequence

import requests
import chromadb
from dotenv import load_dotenv

from .ingest import DocumentChunk

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class PolicyRetriever:
    def __init__(
        self,
        chunks: Sequence[DocumentChunk],
        persist_directory: str | Path = "chroma_db",
    ):
        self.chunks = list(chunks)
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.embedding_model = os.getenv(
            "GEMINI_EMBEDDING_MODEL",
            "gemini-embedding-001",
        )
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required for vector embeddings.")

        database_path = Path(persist_directory)
        database_path.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(database_path))
        self.collection = self.client.get_or_create_collection(
            name="community_library_policy",
            metadata={"hnsw:space": "cosine"},
        )
        self._ensure_index()

    @staticmethod
    def _search_text(chunk: DocumentChunk) -> str:
        return f"{chunk.section}\n{chunk.text}"

    def _embed(self, text: str, task_type: str) -> list[float]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{self.embedding_model}:embedContent"
        )
        response = requests.post(
            url,
            params={"key": self.api_key},
            json={
                "model": f"models/{self.embedding_model}",
                "content": {"parts": [{"text": text}]},
                "taskType": task_type,
            },
            timeout=30,
        )
        response.raise_for_status()
        embedding = response.json().get("embedding", {}).get("values")
        if not embedding:
            raise RuntimeError("Gemini returned an empty embedding.")
        return embedding

    def _ensure_index(self) -> None:
        if self.collection.count() >= len(self.chunks):
            return

        ids = [chunk.chunk_id for chunk in self.chunks]
        documents = [self._search_text(chunk) for chunk in self.chunks]
        embeddings = [
            self._embed(document, "RETRIEVAL_DOCUMENT")
            for document in documents
        ]
        metadatas = [
            {"section": chunk.section, "page": chunk.page}
            for chunk in self.chunks
        ]
        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )

    def retrieve(self, query: str, top_k: int = 4) -> list[DocumentChunk]:
        if not query.strip():
            return []
        query_embedding = self._embed(query, "RETRIEVAL_QUERY")
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self.collection.count()),
        )

        chunks_by_id = {chunk.chunk_id: chunk for chunk in self.chunks}
        retrieved = []
        for chunk_id in result.get("ids", [[]])[0]:
            chunk = chunks_by_id.get(chunk_id)
            if chunk:
                retrieved.append(chunk)
        return retrieved


def format_citation(chunk: DocumentChunk) -> str:
    return f"{chunk.section} (page {chunk.page})"

