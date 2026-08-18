from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class OrderedMixin:
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, index=True)


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(160))
    location: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200))
    availability: Mapped[str] = mapped_column(String(240))
    headline: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(Text)
    short_bio: Mapped[str] = mapped_column(Text)
    years_engineering: Mapped[str] = mapped_column(String(20))
    projects_shipped: Mapped[str] = mapped_column(String(20))
    technologies: Mapped[str] = mapped_column(String(20))


class SocialLink(OrderedMixin, Base):
    __tablename__ = "social_links"

    label: Mapped[str] = mapped_column(String(80))
    url: Mapped[str] = mapped_column(String(500))


class Principle(OrderedMixin, Base):
    __tablename__ = "principles"

    number: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(160))
    text: Mapped[str] = mapped_column(Text)


class Experience(OrderedMixin, Base):
    __tablename__ = "experiences"

    period: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(160))
    company: Mapped[str] = mapped_column(String(160))
    location: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(Text)
    achievements: Mapped[list[str]] = mapped_column(JSON, default=list)
    technologies: Mapped[list[str]] = mapped_column(JSON, default=list)
    published: Mapped[bool] = mapped_column(Boolean, default=True)


class Project(OrderedMixin, Base):
    __tablename__ = "projects"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    index: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(String(220))
    technologies: Mapped[list[str]] = mapped_column(JSON, default=list)
    repository_url: Mapped[str] = mapped_column(String(500))
    featured: Mapped[bool] = mapped_column(Boolean, default=False)
    published: Mapped[bool] = mapped_column(Boolean, default=True)


class ProjectDetail(Base):
    __tablename__ = "project_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    demo: Mapped[dict] = mapped_column(JSON, default=dict)


class SkillGroup(OrderedMixin, Base):
    __tablename__ = "skill_groups"

    title: Mapped[str] = mapped_column(String(160))
    caption: Mapped[str] = mapped_column(String(240))
    skills: Mapped[list[str]] = mapped_column(JSON, default=list)


class Education(OrderedMixin, Base):
    __tablename__ = "education"

    period: Mapped[str] = mapped_column(String(80))
    qualification: Mapped[str] = mapped_column(String(220))
    institution: Mapped[str] = mapped_column(String(220))
    detail: Mapped[str] = mapped_column(Text)


class BlogPost(Base):
    __tablename__ = "blog_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(240))
    excerpt: Mapped[str] = mapped_column(String(500))
    content_html: Mapped[str] = mapped_column(Text)
    featured_image: Mapped[str | None] = mapped_column(String(600), nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)
    reading_minutes: Mapped[int] = mapped_column(Integer, default=1)
    views: Mapped[int] = mapped_column(Integer, default=0)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class BlogComment(Base):
    __tablename__ = "blog_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int | None] = mapped_column(ForeignKey("blog_posts.id", ondelete="CASCADE"), nullable=True, index=True)
    project_slug: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("blog_comments.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="approved", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PostLike(Base):
    __tablename__ = "blog_post_likes"
    __table_args__ = (UniqueConstraint("post_id", "visitor_id", name="uq_post_visitor_like"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("blog_posts.id", ondelete="CASCADE"), index=True)
    visitor_id: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CommentLike(Base):
    __tablename__ = "blog_comment_likes"
    __table_args__ = (UniqueConstraint("comment_id", "visitor_id", name="uq_comment_visitor_like"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    comment_id: Mapped[int] = mapped_column(ForeignKey("blog_comments.id", ondelete="CASCADE"), index=True)
    visitor_id: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="unread", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MediaAsset(Base):
    __tablename__ = "media_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(String(260), unique=True)
    original_name: Mapped[str] = mapped_column(String(260))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(Integer)
    url: Mapped[str] = mapped_column(String(600))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
