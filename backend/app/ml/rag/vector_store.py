"""
Thin wrapper around a persistent Chroma collection. Ported from
samplemodels/healthcare-rag's vector_store.py.

Embeddings run locally via sentence-transformers (all-MiniLM-L6-v2 by
default), so indexing documents needs no API key and costs nothing beyond
CPU time. Chroma runs embedded (PersistentClient, no separate server),
persisting to disk under app/ml/checkpoints/rag/chroma.
"""

from __future__ import annotations

import uuid
from functools import lru_cache

from app.config import get_settings
from app.ml.rag.document_processor import Chunk

settings = get_settings()


@lru_cache(maxsize=1)
def get_client():
    import chromadb

    return chromadb.PersistentClient(path=settings.chroma_persist_dir)


@lru_cache(maxsize=1)
def get_embedding_function():
    from chromadb.utils import embedding_functions

    return embedding_functions.SentenceTransformerEmbeddingFunction(model_name=settings.embedding_model)


def get_collection():
    return get_client().get_or_create_collection(
        name=settings.rag_collection_name,
        embedding_function=get_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )


GLOBAL_SESSION = "__global__"


def add_chunks(chunks: list[Chunk], session_id: str = GLOBAL_SESSION) -> int:
    """session_id scopes a chunk to one uploader: retrieval only ever sees
    the always-indexed sample docs (GLOBAL_SESSION) plus the caller's own
    uploads, so one visitor's uploaded document can't leak into another
    visitor's answers via the shared, persistent collection."""
    if not chunks:
        return 0
    collection = get_collection()
    collection.add(
        ids=[f"{c.source}-{c.chunk_index}-{uuid.uuid4().hex[:8]}" for c in chunks],
        documents=[c.text for c in chunks],
        metadatas=[{"source": c.source, "chunk_index": c.chunk_index, "session_id": session_id} for c in chunks],
    )
    return len(chunks)


def query(question: str, top_k: int, session_id: str | None = None) -> list[dict]:
    collection = get_collection()
    if collection.count() == 0:
        return []

    where = {"session_id": {"$in": [GLOBAL_SESSION, session_id]}} if session_id else {"session_id": GLOBAL_SESSION}
    top_k = min(top_k, collection.count())
    results = collection.query(query_texts=[question], n_results=top_k, where=where)

    hits = []
    for i in range(len(results["ids"][0])):
        distance = results["distances"][0][i]
        hits.append(
            {
                "id": results["ids"][0][i],
                "text": results["documents"][0][i],
                "source": results["metadatas"][0][i]["source"],
                "chunk_index": results["metadatas"][0][i]["chunk_index"],
                "score": round(1 - distance, 4),
            }
        )
    return hits


def list_documents() -> dict[str, int]:
    collection = get_collection()
    if collection.count() == 0:
        return {}
    all_meta = collection.get(include=["metadatas"])["metadatas"]
    counts: dict[str, int] = {}
    for meta in all_meta:
        counts[meta["source"]] = counts.get(meta["source"], 0) + 1
    return counts


def delete_document(filename: str) -> int:
    collection = get_collection()
    existing = collection.get(where={"source": filename})
    ids = existing["ids"]
    if ids:
        collection.delete(ids=ids)
    return len(ids)
