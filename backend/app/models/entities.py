import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="SDC Admin")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    surveys: Mapped[list["Survey"]] = relationship(back_populates="creator")


class Survey(Base):
    __tablename__ = "surveys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    created_by: Mapped[str] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    welcome_message: Mapped[str] = mapped_column(Text, default="")
    thank_you_message: Mapped[str] = mapped_column(
        Text, default="Thank you for sharing your feedback! It helps us make the next SDC Bootcamp even better."
    )
    track: Mapped[str] = mapped_column(String(40), nullable=False, default="Both")
    cohort: Mapped[str] = mapped_column(String(80), nullable=False, default="Cohort 3")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=True)
    prevent_duplicates: Mapped[bool] = mapped_column(Boolean, default=True)
    max_responses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    creator: Mapped["AdminUser"] = relationship(back_populates="surveys")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="survey",
        cascade="all, delete-orphan",
        order_by="Question.sort_order",
    )
    responses: Mapped[list["Response"]] = relationship(
        back_populates="survey", cascade="all, delete-orphan"
    )
    ml_runs: Mapped[list["MLRun"]] = relationship(back_populates="survey", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    survey_id: Mapped[str] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(30), nullable=False)  # rating, nps, single_choice, multi_choice, short_text, long_text, yes_no
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="General")
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    helper_text: Mapped[str] = mapped_column(Text, default="")
    options: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)

    survey: Mapped["Survey"] = relationship(back_populates="questions")
    answers: Mapped[list["Answer"]] = relationship(back_populates="question", cascade="all, delete-orphan")


class Response(Base):
    __tablename__ = "responses"
    __table_args__ = (
        Index("ix_responses_survey_submitted", "survey_id", "submitted_at"),
        Index("ix_responses_track", "track_selected"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    survey_id: Mapped[str] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"), nullable=False, index=True)
    track_selected: Mapped[str] = mapped_column(String(40), nullable=False, default="Both")
    session_label: Mapped[str] = mapped_column(String(80), nullable=False, default="General")
    respondent_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    respondent_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    submission_token: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)

    survey: Mapped["Survey"] = relationship(back_populates="responses")
    answers: Mapped[list["Answer"]] = relationship(back_populates="response", cascade="all, delete-orphan")
    ml_tag: Mapped["ResponseMLTag | None"] = relationship(
        back_populates="response", uselist=False, cascade="all, delete-orphan"
    )


class Answer(Base):
    __tablename__ = "answers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    response_id: Mapped[str] = mapped_column(ForeignKey("responses.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    numeric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    text_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    json_value: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)

    response: Mapped["Response"] = relationship(back_populates="answers")
    question: Mapped["Question"] = relationship(back_populates="answers")


class ResponseMLTag(Base):
    __tablename__ = "response_ml_tags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    response_id: Mapped[str] = mapped_column(
        ForeignKey("responses.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    sentiment_label: Mapped[str] = mapped_column(String(20), nullable=False, default="neutral", index=True)
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    topics: Mapped[list] = mapped_column(JSON, default=list)
    cluster_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mismatch_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    mismatch_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    response: Mapped["Response"] = relationship(back_populates="ml_tag")


class MLRun(Base):
    __tablename__ = "ml_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    survey_id: Mapped[str | None] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"), nullable=True, index=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, default="sdc-ml-v1.0")
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    mode: Mapped[str] = mapped_column(String(30), default="full")  # full | cold_start
    status: Mapped[str] = mapped_column(String(20), default="completed")
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    drivers: Mapped[list] = mapped_column(JSON, default=list)
    clusters: Mapped[list] = mapped_column(JSON, default=list)
    anomalies: Mapped[list] = mapped_column(JSON, default=list)
    data_quality: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    survey: Mapped["Survey | None"] = relationship(back_populates="ml_runs")
    insights: Mapped[list["MLInsight"]] = relationship(back_populates="ml_run", cascade="all, delete-orphan")


class MLInsight(Base):
    __tablename__ = "ml_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    ml_run_id: Mapped[str] = mapped_column(ForeignKey("ml_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    survey_id: Mapped[str | None] = mapped_column(ForeignKey("surveys.id", ondelete="CASCADE"), nullable=True, index=True)
    fingerprint: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    track: Mapped[str] = mapped_column(String(40), nullable=False, default="All")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")  # high, medium, low
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="driver")  # driver, cluster, mismatch, anomaly, rule
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    suggestion: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    is_preliminary: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")  # open, planned, resolved, dismissed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    ml_run: Mapped["MLRun"] = relationship(back_populates="insights")
