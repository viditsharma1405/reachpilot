from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Startup(Base):
    __tablename__ = "startups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    website: Mapped[str] = mapped_column(String(255))
    domain: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text)
    industry: Mapped[str] = mapped_column(String(60), index=True)
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    headquarters: Mapped[str] = mapped_column(String(120), index=True)
    founded_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    funding_stage: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    technologies: Mapped[list] = mapped_column(JSONB, default=list)
    source_urls: Mapped[list] = mapped_column(JSONB, default=list)
    why_selected: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")
    last_verified: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Company email FORMAT evidence from public sources: {pattern, share, agreement, detail, sources}
    email_pattern: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Result of the live DNS MX lookup for the company domain (email-finding pipeline)
    mx_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    mx_records: Mapped[list] = mapped_column(JSONB, default=list)
    mx_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    founders: Mapped[list["Founder"]] = relationship(back_populates="startup", cascade="all, delete-orphan")


class Founder(Base):
    __tablename__ = "founders"
    __table_args__ = (UniqueConstraint("startup_id", "full_name", name="uq_founder_startup_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    startup_id: Mapped[int] = mapped_column(ForeignKey("startups.id", ondelete="CASCADE"), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    designation: Mapped[str] = mapped_column(String(120))
    linkedin_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    background: Mapped[str] = mapped_column(Text, default="")
    education: Mapped[list] = mapped_column(JSONB, default=list)
    previous_companies: Mapped[list] = mapped_column(JSONB, default=list)
    expertise: Mapped[list] = mapped_column(JSONB, default=list)
    # Personal-background facts that create real connections (only when a cited source states them)
    hometown: Mapped[str | None] = mapped_column(String(120), nullable=True)
    activities: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")

    # Email: only ever a publicly listed address. Never a guess.
    public_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_status: Mapped[str] = mapped_column(String(30), default="not_found")
    email_source_url: Mapped[str | None] = mapped_column(String(300), nullable=True)

    source_urls: Mapped[list] = mapped_column(JSONB, default=list)
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified")
    last_verified: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    startup: Mapped[Startup] = relationship(back_populates="founders")
