import hmac
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

import bleach
import jwt
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .database import get_session
from .models import BlogComment, BlogPost, CommentLike, MediaAsset, PostLike, Project


router = APIRouter(prefix="/api/v1", tags=["blog"])
settings = get_settings()
bearer = HTTPBearer(auto_error=False)

ALLOWED_TAGS = [
    "p", "br", "h2", "h3", "h4", "strong", "em", "u", "s", "ul", "ol", "li",
    "blockquote", "pre", "code", "table", "thead", "tbody", "tr", "th", "td", "a",
    "hr", "figure", "figcaption", "img", "span",
]
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "code": ["class"],
    "img": ["src", "alt", "title"],
    "th": ["colspan", "rowspan"],
    "td": ["colspan", "rowspan"],
    "span": ["class"],
}
IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def clean_html(value: str) -> str:
    return bleach.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )


def plain_text(value: str) -> str:
    return " ".join(bleach.clean(value, tags=[], strip=True).split())


def reading_time(value: str) -> int:
    return max(1, math.ceil(len(plain_text(value).split()) / 220))


def make_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:180] or f"post-{uuid4().hex[:8]}"


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


class LoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=500)


class LikePayload(BaseModel):
    visitor_id: str = Field(min_length=8, max_length=100)


class CommentPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=200)
    body: str = Field(min_length=2, max_length=3_000)
    parent_id: int | None = None
    website: str = Field(default="", max_length=300)


class PostPayload(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    slug: str = Field(default="", max_length=180)
    excerpt: str = Field(min_length=10, max_length=500)
    content_html: str = Field(min_length=10, max_length=500_000)
    featured_image: str | None = Field(default=None, max_length=600)
    tags: list[str] = Field(default_factory=list, max_length=20)
    status: Literal["draft", "published"] = "draft"


class CommentStatusPayload(BaseModel):
    status: Literal["approved", "pending", "hidden"]


async def require_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin sign-in required")
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or invalid") from exc
    if payload.get("sub") != settings.admin_email.lower() or payload.get("scope") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return payload["sub"]


async def count_for(session: AsyncSession, model, criterion) -> int:
    return int(await session.scalar(select(func.count(model.id)).where(criterion)) or 0)


async def post_dict(session: AsyncSession, post: BlogPost, include_content: bool = True) -> dict:
    result = {
        "id": post.id,
        "slug": post.slug,
        "title": post.title,
        "excerpt": post.excerpt,
        "featured_image": post.featured_image or "",
        "tags": post.tags or [],
        "status": post.status,
        "reading_minutes": post.reading_minutes,
        "views": post.views,
        "published_at": iso(post.published_at),
        "created_at": iso(post.created_at),
        "updated_at": iso(post.updated_at),
        "like_count": await count_for(session, PostLike, PostLike.post_id == post.id),
        "comment_count": await count_for(
            session,
            BlogComment,
            (BlogComment.post_id == post.id) & (BlogComment.status == "approved"),
        ),
    }
    if include_content:
        result["content_html"] = post.content_html
    return result


async def comment_dict(session: AsyncSession, comment: BlogComment, include_email: bool = False) -> dict:
    result = {
        "id": comment.id,
        "post_id": comment.post_id,
        "project_slug": comment.project_slug,
        "parent_id": comment.parent_id,
        "name": comment.name,
        "body": comment.body,
        "status": comment.status,
        "created_at": iso(comment.created_at),
        "like_count": await count_for(session, CommentLike, CommentLike.comment_id == comment.id),
        "liked": False,
        "replies": [],
    }
    if include_email:
        result["email"] = comment.email
    return result


async def comment_tree(
    session: AsyncSession,
    *,
    post_id: int | None = None,
    project_slug: str | None = None,
    include_all: bool = False,
) -> list[dict]:
    """post_id and project_slug are mutually exclusive -- a comment thread
    belongs to exactly one of a blog post or a project."""
    if post_id is not None:
        criterion = BlogComment.post_id == post_id
    else:
        criterion = BlogComment.project_slug == project_slug
    query = select(BlogComment).where(criterion).order_by(BlogComment.created_at, BlogComment.id)
    if not include_all:
        query = query.where(BlogComment.status == "approved")
    comments = list((await session.scalars(query)).all())
    items = {comment.id: await comment_dict(session, comment) for comment in comments}
    roots: list[dict] = []
    for comment in comments:
        item = items[comment.id]
        if comment.parent_id in items:
            items[comment.parent_id]["replies"].append(item)
        else:
            roots.append(item)
    return roots


async def published_post(session: AsyncSession, slug: str) -> BlogPost:
    post = await session.scalar(
        select(BlogPost).where(BlogPost.slug == slug, BlogPost.status == "published")
    )
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


async def published_project(session: AsyncSession, slug: str) -> Project:
    project = await session.scalar(
        select(Project).where(Project.slug == slug, Project.published.is_(True))
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/admin/login", tags=["admin"])
async def admin_login(payload: LoginPayload):
    email_ok = hmac.compare_digest(payload.email.strip().lower(), settings.admin_email.lower())
    password_ok = hmac.compare_digest(payload.password, settings.admin_password)
    if not (email_ok and password_ok):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    token = jwt.encode(
        {"sub": settings.admin_email.lower(), "scope": "admin", "exp": expires},
        settings.jwt_secret,
        algorithm="HS256",
    )
    return {"access_token": token, "token_type": "bearer", "expires_at": expires.isoformat()}


@router.get("/admin/me", tags=["admin"])
async def admin_me(admin: Annotated[str, Depends(require_admin)]):
    return {"email": admin, "role": "admin"}


@router.get("/blog/posts")
async def list_posts(
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str = Query(default="", max_length=100),
):
    criteria = [BlogPost.status == "published"]
    if search:
        pattern = f"%{search}%"
        criteria.append(or_(BlogPost.title.ilike(pattern), BlogPost.excerpt.ilike(pattern)))
    total = int(await session.scalar(select(func.count(BlogPost.id)).where(*criteria)) or 0)
    posts = list((await session.scalars(
        select(BlogPost).where(*criteria).order_by(BlogPost.published_at.desc(), BlogPost.id.desc()).offset(offset).limit(limit)
    )).all())
    return {"items": [await post_dict(session, post, include_content=False) for post in posts], "total": total}


@router.get("/blog/posts/{slug}")
async def get_post(slug: str, session: Annotated[AsyncSession, Depends(get_session)]):
    post = await published_post(session, slug)
    post.views += 1
    await session.commit()
    await session.refresh(post)
    return await post_dict(session, post)


@router.get("/blog/posts/{slug}/comments")
async def list_comments(slug: str, session: Annotated[AsyncSession, Depends(get_session)]):
    post = await published_post(session, slug)
    return {"items": await comment_tree(session, post_id=post.id)}


@router.post("/blog/posts/{slug}/comments", status_code=201)
async def create_comment(slug: str, payload: CommentPayload, session: Annotated[AsyncSession, Depends(get_session)]):
    post = await published_post(session, slug)
    if payload.website:
        return {"items": await comment_tree(session, post_id=post.id)}
    if "@" not in payload.email or payload.email.startswith("@"):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    if payload.parent_id is not None:
        parent = await session.get(BlogComment, payload.parent_id)
        if parent is None or parent.post_id != post.id:
            raise HTTPException(status_code=400, detail="Reply target does not belong to this post")
    session.add(BlogComment(
        post_id=post.id,
        parent_id=payload.parent_id,
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        body=payload.body.strip(),
        status="approved",
    ))
    await session.commit()
    return {"items": await comment_tree(session, post_id=post.id)}


@router.get("/projects/{slug}/comments")
async def list_project_comments(slug: str, session: Annotated[AsyncSession, Depends(get_session)]):
    project = await published_project(session, slug)
    return {"items": await comment_tree(session, project_slug=project.slug)}


@router.post("/projects/{slug}/comments", status_code=201)
async def create_project_comment(slug: str, payload: CommentPayload, session: Annotated[AsyncSession, Depends(get_session)]):
    project = await published_project(session, slug)
    if payload.website:
        return {"items": await comment_tree(session, project_slug=project.slug)}
    if "@" not in payload.email or payload.email.startswith("@"):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    if payload.parent_id is not None:
        parent = await session.get(BlogComment, payload.parent_id)
        if parent is None or parent.project_slug != project.slug:
            raise HTTPException(status_code=400, detail="Reply target does not belong to this project")
    session.add(BlogComment(
        project_slug=project.slug,
        parent_id=payload.parent_id,
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        body=payload.body.strip(),
        status="approved",
    ))
    await session.commit()
    return {"items": await comment_tree(session, project_slug=project.slug)}


@router.post("/blog/posts/{slug}/like")
async def toggle_post_like(slug: str, payload: LikePayload, session: Annotated[AsyncSession, Depends(get_session)]):
    post = await published_post(session, slug)
    existing = await session.scalar(select(PostLike).where(PostLike.post_id == post.id, PostLike.visitor_id == payload.visitor_id))
    liked = existing is None
    if existing is None:
        session.add(PostLike(post_id=post.id, visitor_id=payload.visitor_id))
    else:
        await session.delete(existing)
    await session.commit()
    return {"liked": liked, "like_count": await count_for(session, PostLike, PostLike.post_id == post.id)}


@router.post("/blog/comments/{comment_id}/like")
async def toggle_comment_like(comment_id: int, payload: LikePayload, session: Annotated[AsyncSession, Depends(get_session)]):
    comment = await session.get(BlogComment, comment_id)
    if comment is None or comment.status != "approved":
        raise HTTPException(status_code=404, detail="Comment not found")
    existing = await session.scalar(select(CommentLike).where(CommentLike.comment_id == comment.id, CommentLike.visitor_id == payload.visitor_id))
    liked = existing is None
    if existing is None:
        session.add(CommentLike(comment_id=comment.id, visitor_id=payload.visitor_id))
    else:
        await session.delete(existing)
    await session.commit()
    return {"liked": liked, "like_count": await count_for(session, CommentLike, CommentLike.comment_id == comment.id)}


@router.get("/admin/stats", tags=["admin"])
async def admin_stats(
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    return {
        "posts": int(await session.scalar(select(func.count(BlogPost.id))) or 0),
        "published": int(await session.scalar(select(func.count(BlogPost.id)).where(BlogPost.status == "published")) or 0),
        "comments": int(await session.scalar(select(func.count(BlogComment.id))) or 0),
        "pending_comments": int(await session.scalar(select(func.count(BlogComment.id)).where(BlogComment.status == "pending")) or 0),
        "likes": int(await session.scalar(select(func.count(PostLike.id))) or 0),
        "views": int(await session.scalar(select(func.coalesce(func.sum(BlogPost.views), 0))) or 0),
    }


@router.get("/admin/posts", tags=["admin"])
async def admin_posts(
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    posts = list((await session.scalars(select(BlogPost).order_by(BlogPost.updated_at.desc(), BlogPost.id.desc()))).all())
    return {"items": [await post_dict(session, post) for post in posts]}


async def unique_slug(session: AsyncSession, requested: str, title: str, post_id: int | None = None) -> str:
    base = make_slug(requested or title)
    candidate = base
    index = 2
    while True:
        existing = await session.scalar(select(BlogPost).where(BlogPost.slug == candidate))
        if existing is None or existing.id == post_id:
            return candidate
        candidate = f"{base[:170]}-{index}"
        index += 1


def apply_post(post: BlogPost, payload: PostPayload, slug: str) -> None:
    post.title = payload.title.strip()
    post.slug = slug
    post.excerpt = payload.excerpt.strip()
    post.content_html = clean_html(payload.content_html)
    post.featured_image = payload.featured_image or None
    post.tags = list(dict.fromkeys(tag.strip() for tag in payload.tags if tag.strip()))[:20]
    post.status = payload.status
    post.reading_minutes = reading_time(post.content_html)
    if payload.status == "published" and post.published_at is None:
        post.published_at = datetime.now(timezone.utc)


@router.post("/admin/posts", tags=["admin"], status_code=201)
async def create_post(
    payload: PostPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    post = BlogPost(
        title=payload.title,
        slug=await unique_slug(session, payload.slug, payload.title),
        excerpt=payload.excerpt,
        content_html=clean_html(payload.content_html),
        tags=[],
    )
    apply_post(post, payload, post.slug)
    session.add(post)
    await session.commit()
    await session.refresh(post)
    return await post_dict(session, post)


@router.put("/admin/posts/{post_id}", tags=["admin"])
async def update_post(
    post_id: int,
    payload: PostPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    post = await session.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    apply_post(post, payload, await unique_slug(session, payload.slug, payload.title, post_id))
    await session.commit()
    await session.refresh(post)
    return await post_dict(session, post)


@router.delete("/admin/posts/{post_id}", tags=["admin"], status_code=204)
async def delete_post(
    post_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    post = await session.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    await session.delete(post)
    await session.commit()


@router.get("/admin/comments", tags=["admin"])
async def admin_comments(
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    comments = list((await session.scalars(select(BlogComment).order_by(BlogComment.created_at.desc()))).all())
    items = []
    for comment in comments:
        item = await comment_dict(session, comment, include_email=True)
        if comment.post_id is not None:
            post = await session.get(BlogPost, comment.post_id)
            item["target"] = post.title if post else "Deleted post"
            item["target_type"] = "post"
        else:
            project = await session.scalar(select(Project).where(Project.slug == comment.project_slug))
            item["target"] = project.title if project else "Deleted project"
            item["target_type"] = "project"
        item.pop("replies", None)
        items.append(item)
    return {"items": items}


@router.patch("/admin/comments/{comment_id}", tags=["admin"])
async def update_comment_status(
    comment_id: int,
    payload: CommentStatusPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    comment = await session.get(BlogComment, comment_id)
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found")
    comment.status = payload.status
    await session.commit()
    return await comment_dict(session, comment)


@router.delete("/admin/comments/{comment_id}", tags=["admin"], status_code=204)
async def delete_comment(
    comment_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    comment = await session.get(BlogComment, comment_id)
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found")
    await session.delete(comment)
    await session.commit()


@router.post("/admin/media", tags=["admin"], status_code=201)
async def upload_media(
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
    file: UploadFile = File(...),
):
    content_type = (file.content_type or "").lower()
    if content_type not in IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG, WebP, or GIF image")
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image must be 5 MB or smaller")
    filename = f"{uuid4().hex}{IMAGE_TYPES[content_type]}"
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)
    url = f"/uploads/{filename}"
    asset = MediaAsset(
        filename=filename,
        original_name=Path(file.filename or "image").name[:260],
        content_type=content_type,
        size=len(content),
        url=url,
    )
    session.add(asset)
    await session.commit()
    await session.refresh(asset)
    return {"id": asset.id, "url": url, "absolute_url": f"{settings.public_base_url.rstrip('/')}{url}", "size": asset.size}
