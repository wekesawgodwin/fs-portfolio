"""
Admin-only CRUD for every piece of site content that used to be seed-only:
profile/about, principles, socials, skill groups, education, experience
(with publish toggle), and project summary fields (with publish toggle).
Also houses the admin side of the contact inbox.

Reuses the require_admin JWT dependency and iso() helper already defined in
blog.py rather than duplicating them.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import services
from ..blog import iso, require_admin
from ..database import get_session
from ..models import ContactMessage, Education, Experience, Principle, Profile, Project, SkillGroup, SocialLink

router = APIRouter(prefix="/api/v1/admin", tags=["admin content"])


async def _ordered_all(session: AsyncSession, model):
    return await services._ordered(session, model)


# ---------------------------------------------------------------- Profile --

class ProfilePayload(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=160)
    location: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=200)
    availability: str = Field(min_length=1, max_length=240)
    headline: str = Field(min_length=1, max_length=300)
    summary: str = Field(min_length=1, max_length=4_000)
    short_bio: str = Field(min_length=1, max_length=4_000)
    years_engineering: str = Field(min_length=1, max_length=20)
    projects_shipped: str = Field(min_length=1, max_length=20)
    technologies: str = Field(min_length=1, max_length=20)


def profile_dict(profile: Profile) -> dict:
    return {
        "name": profile.name, "role": profile.role, "location": profile.location,
        "email": profile.email, "availability": profile.availability, "headline": profile.headline,
        "summary": profile.summary, "short_bio": profile.short_bio,
        "years_engineering": profile.years_engineering, "projects_shipped": profile.projects_shipped,
        "technologies": profile.technologies,
    }


@router.get("/profile")
async def get_profile(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    profile = await session.scalar(select(Profile).limit(1))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not seeded yet")
    return profile_dict(profile)


@router.put("/profile")
async def update_profile(
    payload: ProfilePayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    profile = await session.scalar(select(Profile).limit(1))
    if profile is None:
        profile = Profile(**payload.model_dump())
        session.add(profile)
    else:
        for key, value in payload.model_dump().items():
            setattr(profile, key, value)
    await session.commit()
    await session.refresh(profile)
    return profile_dict(profile)


# ------------------------------------------------------------- Principles --

class PrincipleItem(BaseModel):
    number: str = Field(min_length=1, max_length=10)
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=2_000)


class PrincipleListPayload(BaseModel):
    items: list[PrincipleItem] = Field(max_length=20)


def principle_dict(item: Principle) -> dict:
    return {"number": item.number, "title": item.title, "text": item.text}


@router.get("/principles")
async def list_principles(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = await _ordered_all(session, Principle)
    return {"items": [principle_dict(i) for i in items]}


@router.put("/principles")
async def replace_principles(
    payload: PrincipleListPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    await session.execute(delete(Principle))
    for position, entry in enumerate(payload.items):
        session.add(Principle(**entry.model_dump(), display_order=position))
    await session.commit()
    items = await _ordered_all(session, Principle)
    return {"items": [principle_dict(i) for i in items]}


# --------------------------------------------------------------- Socials --

class SocialItem(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=500)


class SocialListPayload(BaseModel):
    items: list[SocialItem] = Field(max_length=20)


def social_dict(item: SocialLink) -> dict:
    return {"label": item.label, "url": item.url}


@router.get("/socials")
async def list_socials(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = await _ordered_all(session, SocialLink)
    return {"items": [social_dict(i) for i in items]}


@router.put("/socials")
async def replace_socials(
    payload: SocialListPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    await session.execute(delete(SocialLink))
    for position, entry in enumerate(payload.items):
        session.add(SocialLink(**entry.model_dump(), display_order=position))
    await session.commit()
    items = await _ordered_all(session, SocialLink)
    return {"items": [social_dict(i) for i in items]}


# ----------------------------------------------------------- Skill groups --

class SkillGroupItem(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    caption: str = Field(min_length=1, max_length=240)
    skills: list[str] = Field(default_factory=list, max_length=40)


class SkillGroupListPayload(BaseModel):
    items: list[SkillGroupItem] = Field(max_length=20)


def skill_group_dict(item: SkillGroup) -> dict:
    return {"title": item.title, "caption": item.caption, "skills": item.skills}


@router.get("/skill-groups")
async def list_skill_groups(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = await _ordered_all(session, SkillGroup)
    return {"items": [skill_group_dict(i) for i in items]}


@router.put("/skill-groups")
async def replace_skill_groups(
    payload: SkillGroupListPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    await session.execute(delete(SkillGroup))
    for position, entry in enumerate(payload.items):
        session.add(SkillGroup(**entry.model_dump(), display_order=position))
    await session.commit()
    items = await _ordered_all(session, SkillGroup)
    return {"items": [skill_group_dict(i) for i in items]}


# -------------------------------------------------------------- Education --

class EducationItem(BaseModel):
    period: str = Field(min_length=1, max_length=80)
    qualification: str = Field(min_length=1, max_length=220)
    institution: str = Field(min_length=1, max_length=220)
    detail: str = Field(min_length=1, max_length=2_000)


class EducationListPayload(BaseModel):
    items: list[EducationItem] = Field(max_length=20)


def education_dict(item: Education) -> dict:
    return {"period": item.period, "qualification": item.qualification, "institution": item.institution, "detail": item.detail}


@router.get("/education")
async def list_education(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = await _ordered_all(session, Education)
    return {"items": [education_dict(i) for i in items]}


@router.put("/education")
async def replace_education(
    payload: EducationListPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    await session.execute(delete(Education))
    for position, entry in enumerate(payload.items):
        session.add(Education(**entry.model_dump(), display_order=position))
    await session.commit()
    items = await _ordered_all(session, Education)
    return {"items": [education_dict(i) for i in items]}


# ------------------------------------------------------------- Experience --

class ExperiencePayload(BaseModel):
    period: str = Field(min_length=1, max_length=100)
    role: str = Field(min_length=1, max_length=160)
    company: str = Field(min_length=1, max_length=160)
    location: str = Field(min_length=1, max_length=160)
    summary: str = Field(min_length=1, max_length=3_000)
    achievements: list[str] = Field(default_factory=list, max_length=30)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    published: bool = True


class ReorderPayload(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


def experience_dict(item: Experience) -> dict:
    return {
        "id": item.id, "period": item.period, "role": item.role, "company": item.company,
        "location": item.location, "summary": item.summary, "achievements": item.achievements,
        "technologies": item.technologies, "published": item.published,
    }


@router.get("/experiences")
async def list_experiences(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = await _ordered_all(session, Experience)
    return {"items": [experience_dict(i) for i in items]}


@router.post("/experiences", status_code=201)
async def create_experience(
    payload: ExperiencePayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    max_order = await session.scalar(select(func.max(Experience.display_order)))
    item = Experience(**payload.model_dump(), display_order=(max_order or 0) + 1)
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return experience_dict(item)


@router.put("/experiences/{item_id}")
async def update_experience(
    item_id: int,
    payload: ExperiencePayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    item = await session.get(Experience, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Experience not found")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    await session.commit()
    await session.refresh(item)
    return experience_dict(item)


@router.delete("/experiences/{item_id}", status_code=204)
async def delete_experience(
    item_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    item = await session.get(Experience, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Experience not found")
    await session.delete(item)
    await session.commit()


@router.post("/experiences/reorder")
async def reorder_experiences(
    payload: ReorderPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    for position, item_id in enumerate(payload.ids):
        item = await session.get(Experience, item_id)
        if item is not None:
            item.display_order = position
    await session.commit()
    items = await _ordered_all(session, Experience)
    return {"items": [experience_dict(i) for i in items]}


# --------------------------------------------------------------- Projects --

class ProjectSummaryPayload(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    category: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=3_000)
    outcome: str = Field(min_length=1, max_length=220)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    repository_url: str = Field(default="", max_length=500)
    featured: bool = False
    published: bool = True


class ReorderSlugPayload(BaseModel):
    slugs: list[str] = Field(min_length=1, max_length=200)


def project_summary_dict(item: Project) -> dict:
    return {
        "slug": item.slug, "index": item.index, "title": item.title, "category": item.category,
        "description": item.description, "outcome": item.outcome, "technologies": item.technologies,
        "repository_url": item.repository_url, "featured": item.featured, "published": item.published,
    }


@router.get("/projects")
async def list_admin_projects(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = await _ordered_all(session, Project)
    return {"items": [project_summary_dict(i) for i in items]}


@router.put("/projects/{slug}")
async def update_project(
    slug: str,
    payload: ProjectSummaryPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    item = await session.scalar(select(Project).where(Project.slug == slug))
    if item is None:
        raise HTTPException(status_code=404, detail="Project not found")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    await session.commit()
    await session.refresh(item)
    return project_summary_dict(item)


@router.post("/projects/reorder")
async def reorder_projects(
    payload: ReorderSlugPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    for position, slug in enumerate(payload.slugs):
        item = await session.scalar(select(Project).where(Project.slug == slug))
        if item is not None:
            item.display_order = position
    await session.commit()
    items = await _ordered_all(session, Project)
    return {"items": [project_summary_dict(i) for i in items]}


# ------------------------------------------------------------------ Inbox --

def message_dict(item: ContactMessage) -> dict:
    return {
        "id": item.id, "name": item.name, "email": item.email, "message": item.message,
        "status": item.status, "created_at": iso(item.created_at),
    }


class InboxStatusPayload(BaseModel):
    status: Literal["unread", "read"]


@router.get("/inbox")
async def list_inbox(session: Annotated[AsyncSession, Depends(get_session)], _: Annotated[str, Depends(require_admin)]):
    items = list((await session.scalars(select(ContactMessage).order_by(ContactMessage.created_at.desc()))).all())
    return {"items": [message_dict(i) for i in items], "unread": sum(1 for i in items if i.status == "unread")}


@router.patch("/inbox/{message_id}")
async def update_inbox_status(
    message_id: int,
    payload: InboxStatusPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    item = await session.get(ContactMessage, message_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Message not found")
    item.status = payload.status
    await session.commit()
    return message_dict(item)


@router.delete("/inbox/{message_id}", status_code=204)
async def delete_inbox_message(
    message_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[str, Depends(require_admin)],
):
    item = await session.get(ContactMessage, message_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Message not found")
    await session.delete(item)
    await session.commit()
