import io

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.ml.rag import engine, vector_store

router = APIRouter(prefix="/api/v1/rag", tags=["rag"])

ALLOWED_SUFFIXES = {".txt", ".md", ".pdf"}
MAX_BYTES = 8 * 1024 * 1024


class RagQuery(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    session_id: str | None = Field(default=None, max_length=100)


@router.post("/query")
def query(payload: RagQuery):
    return engine.answer_question(payload.question, session_id=payload.session_id)


@router.get("/documents")
def list_documents():
    return vector_store.list_documents()


@router.post("/documents")
async def upload_document(file: UploadFile = File(...), session_id: str | None = Form(default=None)):
    name = file.filename or "upload.txt"
    suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Only .txt, .md, and .pdf files are supported")

    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Document must be 8 MB or smaller")

    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    else:
        text = content.decode("utf-8", errors="ignore")

    chunk_count = engine.index_document(name, text, session_id=session_id or vector_store.GLOBAL_SESSION)
    if chunk_count == 0:
        raise HTTPException(status_code=422, detail="No indexable text was found in this document")
    return {"filename": name, "chunks_indexed": chunk_count}
