"""
Turns raw files into overlapping, sentence-aware text chunks ready for
embedding. Ported from samplemodels/healthcare-rag's document_processor.py.

Chunking strategy: fixed-size character windows with overlap, snapped to
the nearest sentence boundary where possible so chunks don't cut off
mid-sentence -- this measurably helps retrieval and generation quality
over naive character-count splitting.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120


@dataclass
class Chunk:
    text: str
    chunk_index: int
    source: str


def load_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    raise ValueError(f"Unsupported file type: {suffix}")


def chunk_text(text: str, source: str, chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP) -> list[Chunk]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    sentence_ends = [m.end() for m in re.finditer(r"[.!?](?:\s|$)", text)]

    chunks: list[Chunk] = []
    start = 0
    index = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            candidates = [s for s in sentence_ends if start + 200 < s <= end]
            if candidates:
                end = candidates[-1]

        chunk_str = text[start:end].strip()
        if chunk_str:
            chunks.append(Chunk(text=chunk_str, chunk_index=index, source=source))
            index += 1

        if end >= len(text):
            break
        start = max(end - chunk_overlap, start + 1)

    return chunks
