"""
Ties retrieval and generation together: embeds the question, retrieves
top-k chunks from the vector store, and decides grounding status from the
retrieval similarity score BEFORE deciding whether to generate at all --
a ~77M-param fine-tuned model isn't trusted to reliably say "I don't know"
on its own, so that judgment is made deterministically from retrieval
scores instead (the same discipline a hosted-LLM RAG system enforces via
a system prompt, just implemented as an explicit threshold here).
"""

from __future__ import annotations

from pathlib import Path

from app.config import get_settings
from app.ml.rag import generator, vector_store
from app.ml.rag.document_processor import chunk_text

UNSUPPORTED_MESSAGE = (
    "I could not find enough evidence in the indexed references to answer that question. "
    "Try asking about diabetes monitoring, hypertension, or colorectal screening, or add a relevant document."
)

SCORE_UNSUPPORTED = 0.35
SCORE_SUPPORTED = 0.55


def answer_question(question: str, session_id: str | None = None, top_k: int | None = None) -> dict:
    settings = get_settings()
    top_k = top_k or settings.rag_top_k
    hits = vector_store.query(question, top_k=top_k, session_id=session_id)

    if not hits or hits[0]["score"] < SCORE_UNSUPPORTED:
        return {"question": question, "answer": UNSUPPORTED_MESSAGE, "sources": [], "grounding": "unsupported"}

    grounding = "supported" if hits[0]["score"] >= SCORE_SUPPORTED else "partial"
    answer = generator.generate(question, hits)

    sources = [
        {"title": h["source"], "section": f"Passage {h['chunk_index'] + 1}", "excerpt": h["text"], "score": h["score"]}
        for h in hits
    ]
    return {"question": question, "answer": answer, "sources": sources, "grounding": grounding}


def index_document(filename: str, text: str, session_id: str = vector_store.GLOBAL_SESSION) -> int:
    chunks = chunk_text(text, source=filename)
    return vector_store.add_chunks(chunks, session_id=session_id)


def seed_sample_documents() -> None:
    settings = get_settings()
    sample_dir = Path(settings.ml_checkpoint_dir).parent.parent / "data" / "sample_docs"
    indexed = vector_store.list_documents()
    for path in sorted(sample_dir.glob("*.txt")):
        if path.name in indexed:
            continue
        index_document(path.name, path.read_text(encoding="utf-8"))
