from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


SECTION_NAMES = (
    "Introduction",
    "Library Schedule and Facilities",
    "Membership Administration",
    "Collection and Lending Policy",
    "Returns, Overdue Materials, and Damage",
    "Public Computer Use",
    "Learning Programs and Community Events",
    "Conduct and Care of Facilities",
    "Assistance and Policy Enquiries",
)


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    section: str
    page: int
    chunk_id: str


def clean_text(text: str) -> str:
    text = text.replace("\ufffd", "GBP ")
    text = text.replace("\u25a0", "GBP ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(pdf_path: Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(pdf_path))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        pages.append((index, clean_text(page.extract_text() or "")))
    return pages


def infer_section(text: str, previous: str = "Introduction") -> str:
    for heading in SECTION_NAMES:
        if re.search(rf"(?m)^\\s*{re.escape(heading)}\\s*$", text):
            return heading
    return previous


def split_into_sections(pdf_path: Path) -> list[dict]:
    sections: list[dict] = []
    current_section = "Introduction"
    current_text: list[str] = []
    current_pages: list[int] = []

    for page_number, page_text in extract_pages(pdf_path):
        lines = page_text.splitlines()
        for line in lines:
            stripped = line.strip()
            if stripped in SECTION_NAMES:
                if current_text:
                    sections.append(
                        {
                            "section": current_section,
                            "text": clean_text("\n".join(current_text)),
                            "page": min(current_pages),
                        }
                    )
                current_section = stripped
                current_text = [stripped]
                current_pages = [page_number]
            else:
                if stripped:
                    current_text.append(stripped)
                    if page_number not in current_pages:
                        current_pages.append(page_number)

    if current_text:
        sections.append(
            {
                "section": current_section,
                "text": clean_text("\n".join(current_text)),
                "page": min(current_pages),
            }
        )
    return sections


def chunk_document(pdf_path: Path, max_words: int = 260) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for section in split_into_sections(pdf_path):
        words = section["text"].split()
        for start in range(0, len(words), max_words):
            piece = " ".join(words[start : start + max_words])
            piece_words = piece.split()
            if not piece_words:
                continue
            chunk_id = f"{section['section']}-{start}-{len(piece_words)}"
            chunks.append(
                DocumentChunk(
                    text=piece,
                    section=section["section"],
                    page=section["page"],
                    chunk_id=chunk_id,
                )
            )
    return chunks


def load_policy_chunks(pdf_path: Path) -> list[DocumentChunk]:
    chunks = chunk_document(pdf_path)
    if not chunks:
        raise ValueError("No text could be extracted from the policy PDF.")
    return chunks

