from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Education, Experience, Principle, Profile, Project, ProjectDetail, SkillGroup, SocialLink
from .seed_data import SEED_DATA
from .blog_seed import seed_blog


async def seed_database(session: AsyncSession) -> None:
    existing_profile = await session.scalar(select(Profile.id).limit(1))
    if existing_profile is None:
        session.add(Profile(**SEED_DATA["profile"]))
        for position, item in enumerate(SEED_DATA["socials"]):
            session.add(SocialLink(**item, display_order=position))
        for position, item in enumerate(SEED_DATA["principles"]):
            session.add(Principle(**item, display_order=position))
        for position, item in enumerate(SEED_DATA["experiences"]):
            session.add(Experience(**item, display_order=position))
        for position, item in enumerate(SEED_DATA["skill_groups"]):
            session.add(SkillGroup(**item, display_order=position))
        for position, item in enumerate(SEED_DATA["education"]):
            session.add(Education(**item, display_order=position))

    await sync_project_content(session)
    await seed_blog(session)
    await session.commit()


async def sync_project_content(session: AsyncSession) -> None:
    """Seed the four portfolio projects on first boot only. Once a Project or
    ProjectDetail row exists, it belongs to the admin (edited via
    /api/v1/admin/projects) and must survive redeploys, so this never
    overwrites an existing row -- only inserts ones that are missing."""
    retired_seed_slugs = ["vision-quality", "forecasting", "semantic-search", "ml-observatory"]
    await session.execute(delete(Project).where(Project.slug.in_(retired_seed_slugs)))

    existing_slugs = set((await session.scalars(select(Project.slug))).all())
    existing_detail_slugs = set((await session.scalars(select(ProjectDetail.project_slug))).all())
    summary_fields = {
        "slug", "index", "title", "category", "description", "outcome",
        "technologies", "repository_url", "featured",
    }

    for position, source in enumerate(SEED_DATA["projects"]):
        if source["slug"] not in existing_slugs:
            summary = {key: value for key, value in source.items() if key in summary_fields}
            session.add(Project(**summary, display_order=position))

        if source["slug"] not in existing_detail_slugs:
            session.add(ProjectDetail(
                project_slug=source["slug"],
                detail=source["detail"],
                demo=source["demo"],
            ))


async def _ordered(session: AsyncSession, model, published_only: bool = False):
    query = select(model)
    if published_only:
        query = query.where(model.published.is_(True))
    query = query.order_by(model.display_order, model.id)
    result = await session.scalars(query)
    return list(result)


async def get_portfolio(session: AsyncSession) -> dict:
    profile = await session.scalar(select(Profile).limit(1))
    if profile is None:
        await seed_database(session)
        profile = await session.scalar(select(Profile).limit(1))

    socials = await _ordered(session, SocialLink)
    principles = await _ordered(session, Principle)
    experiences = await _ordered(session, Experience, published_only=True)
    projects = await _ordered(session, Project, published_only=True)
    project_details = {
        item.project_slug: item for item in (await session.scalars(select(ProjectDetail))).all()
    }
    skill_groups = await _ordered(session, SkillGroup)
    education = await _ordered(session, Education)

    return {
        "profile": {
            "name": profile.name,
            "role": profile.role,
            "location": profile.location,
            "email": profile.email,
            "availability": profile.availability,
            "headline": profile.headline,
            "summary": profile.summary,
            "short_bio": profile.short_bio,
            "years_engineering": profile.years_engineering,
            "projects_shipped": profile.projects_shipped,
            "technologies": profile.technologies,
        },
        "socials": [{"label": item.label, "url": item.url} for item in socials],
        "principles": [{"number": item.number, "title": item.title, "text": item.text} for item in principles],
        "experiences": [
            {
                "period": item.period,
                "role": item.role,
                "company": item.company,
                "location": item.location,
                "summary": item.summary,
                "achievements": item.achievements,
                "technologies": item.technologies,
            }
            for item in experiences
        ],
        "projects": [
            {
                "slug": item.slug,
                "index": item.index,
                "title": item.title,
                "category": item.category,
                "description": item.description,
                "outcome": item.outcome,
                "technologies": item.technologies,
                "repository_url": item.repository_url,
                "featured": item.featured,
                "detail": project_details[item.slug].detail if item.slug in project_details else {},
                "demo": project_details[item.slug].demo if item.slug in project_details else {},
            }
            for item in projects
        ],
        "skill_groups": [{"title": item.title, "caption": item.caption, "skills": item.skills} for item in skill_groups],
        "education": [
            {
                "period": item.period,
                "qualification": item.qualification,
                "institution": item.institution,
                "detail": item.detail,
            }
            for item in education
        ],
    }


async def get_project_by_slug(session: AsyncSession, slug: str) -> dict | None:
    portfolio = await get_portfolio(session)
    return next((project for project in portfolio["projects"] if project["slug"] == slug), None)
