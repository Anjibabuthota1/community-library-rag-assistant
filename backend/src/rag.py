from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import requests

from .retrieval import PolicyRetriever, format_citation

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass


@dataclass(frozen=True)
class RAGAnswer:
    answer: str
    sources: list[str]
    mode: str
    detail: str = ""


class PolicyRAG:
    def __init__(self, pdf_path, chunks):
        base_directory = Path(pdf_path).resolve().parent.parent
        self.retriever = PolicyRetriever(
            chunks,
            persist_directory=base_directory / "chroma_db",
        )

    def _gemini_answer(self, question: str, context: str) -> tuple[str | None, str]:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None, "GEMINI_API_KEY is missing."

        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:generateContent"
        )
        try:
            response = requests.post(
                url,
                params={"key": api_key},
                json={
                    "systemInstruction": {
                        "parts": [
                            {
                                "text": (
                                    "Answer only using the Community Library policy context. "
                                    "If the context does not contain the answer, say it is "
                                    "not specified. Keep the answer concise and factual."
                                )
                            }
                        ]
                    },
                    "contents": [
                        {
                            "role": "user",
                            "parts": [
                                {
                                    "text": (
                                        f"Policy context:\n{context}\n\n"
                                        f"Question:\n{question}"
                                    )
                                }
                            ],
                        }
                    ],
                    "generationConfig": {
                        "temperature": 0,
                    },
                },
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            candidates = data.get("candidates", [])
            if not candidates:
                return None, "Gemini returned no candidates."
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(part.get("text", "") for part in parts).strip()
            return (text, "") if text else (None, "Gemini returned an empty answer.")
        except requests.RequestException as exc:
            status = getattr(exc.response, "status_code", None)
            response_text = getattr(exc.response, "text", "")
            if status:
                return None, f"Gemini HTTP {status}: {response_text[:300]}"
            return None, f"Gemini request failed: {exc}"

    def ask(self, question: str, top_k: int = 4) -> RAGAnswer:
        chunks = self.retriever.retrieve(question, top_k=top_k)
        if not chunks:
            return RAGAnswer(
                answer=(
                    "I could not find relevant policy information for that question."
                ),
                sources=[],
                mode="no-retrieval",
            )

        context_parts = [
            f"[Source: {format_citation(chunk)}]\n{chunk.text}"
            for chunk in chunks
        ]
        context = "\n\n".join(context_parts)
        sources = list(dict.fromkeys(format_citation(chunk) for chunk in chunks))

        if not os.getenv("GEMINI_API_KEY"):
            return RAGAnswer(
                answer="Gemini is not configured. Set GEMINI_API_KEY to use the app.",
                sources=sources,
                mode="gemini-not-configured",
            )

        answer, detail = self._gemini_answer(question, context)
        if not answer:
            answer = "Gemini could not generate an answer for this question."

        return RAGAnswer(
            answer=answer.strip(),
            sources=sources,
            mode="gemini",
            detail=detail,
        )
