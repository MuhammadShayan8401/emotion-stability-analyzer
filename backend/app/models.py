from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    plan: Mapped[str] = mapped_column(String(20), default="free")
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sessions = relationship("CamSession", cascade="all, delete-orphan", back_populates="user")
    checkins = relationship("TextCheckin", cascade="all, delete-orphan", back_populates="user")


class CamSession(Base):
    """One live camera session. Only aggregated emotion samples are stored, never video or frames."""

    __tablename__ = "cam_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    seconds: Mapped[float] = mapped_column(Float, default=0.0)
    frames: Mapped[int] = mapped_column(Integer, default=0)
    face_frames: Mapped[int] = mapped_column(Integer, default=0)  # frames in which a face was found (presence)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)  # practice prompt, e.g. 'Tell me about yourself'
    # speech stats (optional, sent by the browser at the end; the transcript itself is never sent or stored)
    words: Mapped[int | None] = mapped_column(Integer, nullable=True)
    speech_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    fillers: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    user = relationship("User", back_populates="sessions")
    samples = relationship("EmotionSample", cascade="all, delete-orphan", back_populates="session")


class EmotionSample(Base):
    __tablename__ = "emotion_samples"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("cam_sessions.id", ondelete="CASCADE"), index=True)
    t: Mapped[float] = mapped_column(Float)  # seconds since session start
    happy: Mapped[float] = mapped_column(Float)
    neutral: Mapped[float] = mapped_column(Float)
    sad: Mapped[float] = mapped_column(Float)

    session = relationship("CamSession", back_populates="samples")


class TextCheckin(Base):
    """Text itself is NOT stored; only the model output."""

    __tablename__ = "text_checkins"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    label: Mapped[str] = mapped_column(String(20))
    probs: Mapped[dict] = mapped_column(JSON)

    user = relationship("User", back_populates="checkins")


class WaitlistEntry(Base):
    """Interest in paid plans (billing is not built yet). Used to validate demand before charging."""

    __tablename__ = "waitlist"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    plan: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ContactMessage(Base):
    __tablename__ = "contact_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255))
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CustomPrompt(Base):
    __tablename__ = "custom_prompts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PromptSet(Base):
    """A coach's shared set of practice questions, visible to the coach's linked learners."""

    __tablename__ = "prompt_sets"
    id: Mapped[int] = mapped_column(primary_key=True)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    prompts: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CoachLink(Base):
    """Invite from a coach to a learner. The learner decides whether the coach may see their session summaries."""

    __tablename__ = "coach_links"
    __table_args__ = (UniqueConstraint("coach_id", "learner_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    coach_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    learner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    share_sessions: Mapped[bool] = mapped_column(Boolean, default=False)  # learner-controlled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
