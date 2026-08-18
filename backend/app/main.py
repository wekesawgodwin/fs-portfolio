import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from . import models  # noqa: F401 - registers SQLAlchemy metadata
from .config import get_settings
from .database import Base, SessionLocal, engine, get_session
from .interactive import parse_claim_receipt
from .models import ContactMessage
from .blog import router as blog_router
from .routers.admin_content import router as admin_content_router
from .routers.fraud import router as fraud_router
from .routers.market import router as market_router
from .routers.rag import router as rag_router
from .services import get_portfolio, get_project_by_slug, seed_database

settings = get_settings()
logger = logging.getLogger("uvicorn.error")
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)


SCHEMA_PATCHES = (
    "ALTER TABLE projects ADD COLUMN IF NOT EXISTS published BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE experiences ADD COLUMN IF NOT EXISTS published BOOLEAN NOT NULL DEFAULT true",
    "ALTER TABLE blog_comments ADD COLUMN IF NOT EXISTS project_slug VARCHAR(120)",
    "ALTER TABLE blog_comments ALTER COLUMN post_id DROP NOT NULL",
    "CREATE INDEX IF NOT EXISTS ix_blog_comments_project_slug ON blog_comments (project_slug)",
)


async def initialise_database() -> None:
    for attempt in range(10):
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
                for statement in SCHEMA_PATCHES:
                    await connection.execute(text(statement))
            async with SessionLocal() as session:
                await seed_database(session)
            return
        except Exception:
            if attempt == 9:
                raise
            await asyncio.sleep(2)


def seed_rag_documents() -> None:
    """Best-effort: index the sample healthcare docs into the vector store.
    Runs as a detached background task (see lifespan below), never awaited
    during startup -- the embedding-model download/load this triggers has
    no hard time bound, and /health plus every non-RAG endpoint must stay
    available regardless of how long it takes or whether it hangs."""
    try:
        from .ml.rag.engine import seed_sample_documents

        seed_sample_documents()
    except Exception:  # noqa: BLE001
        logger.exception("RAG sample-document seeding failed; continuing")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await initialise_database()
    # Fire-and-forget: intentionally not awaited. Keep a reference so it
    # isn't garbage-collected mid-flight.
    seed_task = asyncio.create_task(asyncio.to_thread(seed_rag_documents))
    yield
    seed_task.cancel()
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Database-backed content API for the machine learning engineer portfolio.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(blog_router)
app.include_router(admin_content_router)
app.include_router(fraud_router)
app.include_router(market_router)
app.include_router(rag_router)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.get("/health", tags=["system"])
async def health(session: AsyncSession = Depends(get_session)):
    await session.execute(text("SELECT 1"))
    return {"status": "healthy", "service": settings.app_name}


@app.get("/api/v1/portfolio", tags=["portfolio"])
async def portfolio(session: AsyncSession = Depends(get_session)):
    return await get_portfolio(session)


@app.get("/api/v1/projects/{slug}", tags=["portfolio"])
async def project_detail(slug: str, session: AsyncSession = Depends(get_session)):
    project = await get_project_by_slug(session, slug)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


class ContactPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=200)
    message: str = Field(min_length=2, max_length=3_000)
    website: str = Field(default="", max_length=300)


@app.post("/api/v1/contact", tags=["contact"], status_code=201)
async def submit_contact_message(payload: ContactPayload, session: AsyncSession = Depends(get_session)):
    """Public contact-form submission. website is a honeypot field -- a
    non-empty value means a bot filled it in, so the request is accepted
    but silently dropped, matching the blog comment form's spam handling."""
    if payload.website:
        return {"status": "received"}
    if "@" not in payload.email or payload.email.startswith("@"):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    session.add(ContactMessage(name=payload.name.strip(), email=payload.email.strip().lower(), message=payload.message.strip()))
    await session.commit()
    return {"status": "received"}


@app.get("/api/v1/resume.pdf", tags=["portfolio"])
async def download_resume(session: AsyncSession = Depends(get_session)):
    from .resume.generate import render_resume_pdf

    portfolio = await get_portfolio(session)
    try:
        pdf_bytes = render_resume_pdf(portfolio)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Resume generation failed")
        raise HTTPException(status_code=503, detail="Resume generation is temporarily unavailable") from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="resume.pdf"'},
    )


@app.post("/api/v1/fraud/receipt", tags=["interactive demos"])
async def fraud_receipt(file: UploadFile = File(...)):
    """Accept a receipt and extract text fields when the upload is TXT, CSV, or JSON."""
    content = await file.read(8 * 1024 * 1024 + 1)
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Receipt must be 8 MB or smaller")
    allowed = {".png", ".jpg", ".jpeg", ".webp", ".pdf", ".txt", ".csv", ".json"}
    suffix = Path(file.filename or "upload").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(status_code=415, detail="Unsupported receipt format")
    return parse_claim_receipt(file.filename or "upload", file.content_type or "application/octet-stream", content)
