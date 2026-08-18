"""
Builds (question, context, answer) supervised pairs for fine-tuning the
RAG demo's mini generation model, from two sources:

  1. The 3 curated question/answer/source triples already written into
     project_data.json's healthcare-rag demo (human-written, high quality).
  2. Every chunk the PRODUCTION chunker (app.ml.rag.document_processor
     .chunk_text, the same function vector_store indexing calls) produces
     from the 3 sample docs, each paired with a templated question.

Using the production chunker for (2) instead of a separate ad-hoc
section splitter matters: it's what makes the training distribution match
what retrieval actually hands the model at inference time. An earlier
version of this script parsed its own blank-line-delimited sections,
which don't line up with the 800-char sentence-snapped chunks Chroma
actually returns -- a chunk that happens to straddle two topics (e.g.
"Cancer Screening" covering breast, cervical, colorectal, and lung in one
800-char window) was never seen in that shape during fine-tuning, and the
model would extract the wrong sentence from it at query time. Training on
the real chunk boundaries fixes that train/serve mismatch directly.

Usage:
    backend/.venv/Scripts/python -m app.ml.training.build_rag_dataset

Produces app/ml/checkpoints/rag/finetune_pairs.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.ml.rag.document_processor import chunk_text

PROJECT_DATA_PATH = Path(__file__).resolve().parents[2] / "project_data.json"
SAMPLE_DOCS_DIR = Path(__file__).resolve().parents[2] / "data" / "sample_docs"
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "ml" / "checkpoints" / "rag" / "finetune_pairs.json"


def templated_pairs_from_chunks(text: str, source: str) -> list[dict]:
    pairs = []
    for chunk in chunk_text(text, source=source):
        topic = " ".join(chunk.text.split()[:8]).rstrip(",.;:")
        pairs.append({
            "question": f"What does the reference say about {topic.lower()}?",
            "context": [{"title": source, "section": f"Passage {chunk.chunk_index + 1}", "excerpt": chunk.text}],
            "answer": f"{chunk.text} [1]",
        })
    return pairs


def curated_pairs() -> list[dict]:
    data = json.loads(PROJECT_DATA_PATH.read_text(encoding="utf-8"))
    project = next(p for p in data if p["slug"] == "healthcare-rag")
    pairs = []
    for item in project["demo"]["questions"]:
        context = [{"title": s["title"], "section": s["section"], "excerpt": s["excerpt"]} for s in item["sources"]]
        pairs.append({"question": item["question"], "context": context, "answer": item["answer"]})
    return pairs


def main():
    all_pairs = curated_pairs()
    for doc_path in sorted(SAMPLE_DOCS_DIR.glob("*.txt")):
        text = doc_path.read_text(encoding="utf-8")
        all_pairs.extend(templated_pairs_from_chunks(text, doc_path.name))

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(all_pairs, indent=2))
    print(f"Wrote {len(all_pairs)} fine-tuning pairs to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
