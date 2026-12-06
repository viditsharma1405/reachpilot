from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.startup import Founder, Startup

OUTREACH_STATUSES = ("draft", "approved", "sent_test", "replied", "follow_up", "rejected")


class MatchResult(Base):
    """Persisted output of the matching engine for one (candidate, founder) pair."""

    __tablename__ = "match_results"
    __table_args__ = (UniqueConstraint("user_id", "founder_id", name="uq_match_user_founder"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    founder_id: Mapped[int] = mapped_column(ForeignKey("founders.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float, index=True)
    components: Mapped[dict] = mapped_column(JSONB, default=dict)
    reasons: Mapped[list] = mapped_column(JSONB, default=list)
    commonalities: Mapped[list] = mapped_column(JSONB, default=list)
    matched_skills: Mapped[list] = mapped_column(JSONB, default=list)
    semantic_method: Mapped[str] = mapped_column(String(30), default="tfidf")
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    founder: Mapped[Founder] = relationship()


class Outreach(Base):
    """One email thread with one founder. The unique constraint prevents duplicate outreach."""

    __tablename__ = "outreach"
    __table_args__ = (UniqueConstraint("user_id", "founder_id", name="uq_outreach_user_founder"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    founder_id: Mapped[int] = mapped_column(ForeignKey("founders.id", ondelete="CASCADE"), index=True)
    startup_id: Mapped[int] = mapped_column(ForeignKey("startups.id", ondelete="CASCADE"), index=True)

    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    personalization: Mapped[list] = mapped_column(JSONB, default=list)
    facts_used: Mapped[list] = mapped_column(JSONB, default=list)
    generation_method: Mapped[str] = mapped_column(String(100), default="template")
    generation_warnings: Mapped[list] = mapped_column(JSONB, default=list)
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    notes: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    send_attempts: Mapped[int] = mapped_column(Integer, default=0)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)

    founder: Mapped[Founder] = relationship()
    startup: Mapped[Startup] = relationship()
    events: Mapped[list["OutreachEvent"]] = relationship(
        back_populates="outreach", cascade="all, delete-orphan", order_by="OutreachEvent.created_at"
    )


class OutreachEvent(Base):
    """Audit trail: every status change, edit, send attempt — 'what happened next'."""

    __tablename__ = "outreach_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    outreach_id: Mapped[int] = mapped_column(ForeignKey("outreach.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(30))
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    outreach: Mapped[Outreach] = relationship(back_populates="events")
