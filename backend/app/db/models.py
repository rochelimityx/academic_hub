from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Paper(Base):
    __tablename__ = "papers"
    __table_args__ = (
        UniqueConstraint("venue", "year", "external_id", name="uq_paper_venue_year_ext"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    venue: Mapped[str] = mapped_column(String(32), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    external_id: Mapped[str] = mapped_column(String(128), index=True)

    title: Mapped[str] = mapped_column(String(512), index=True)
    authors_json: Mapped[str] = mapped_column(Text, default="[]")
    abstract: Mapped[str] = mapped_column(Text, default="")
    detail_url: Mapped[str] = mapped_column(String(512), default="")
    pdf_url: Mapped[str] = mapped_column(String(512), default="")
    supp_url: Mapped[str] = mapped_column(String(512), default="")
    bibtex: Mapped[str] = mapped_column(Text, default="")
    version_type: Mapped[str] = mapped_column(String(32), default="camera_ready")

    # Sync & Google Drive fields
    sync_status: Mapped[str] = mapped_column(String(32), default="metadata_only", index=True)
    drive_file_id: Mapped[str] = mapped_column(String(128), default="")
    drive_web_view_link: Mapped[str] = mapped_column(String(512), default="")
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    error_message: Mapped[str] = mapped_column(Text, default="")

    # Phase 2 Academic Management fields (built-in early to avoid breaking migrations)
    read_status: Mapped[str] = mapped_column(String(32), default="unread", index=True)
    starred: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    tags_json: Mapped[str] = mapped_column(Text, default="[]")
    notes: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SyncJob(Base):
    __tablename__ = "sync_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    venue: Mapped[str] = mapped_column(String(32), index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    mode: Mapped[str] = mapped_column(String(32), default="metadata_only")  # metadata_only | download_and_sync
    include_abstracts: Mapped[bool] = mapped_column(Boolean, default=False)
    limit_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    total_papers: Mapped[int] = mapped_column(Integer, default=0)
    processed_papers: Mapped[int] = mapped_column(Integer, default=0)
    synced_papers: Mapped[int] = mapped_column(Integer, default=0)
    failed_papers: Mapped[int] = mapped_column(Integer, default=0)
    log_message: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TopicScreeningRun(Base):
    __tablename__ = "topic_screening_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    topic: Mapped[str] = mapped_column(Text)
    venue: Mapped[str] = mapped_column(String(32), default="")
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scope: Mapped[str] = mapped_column(String(32), default="all")  # all | not_synced | synced
    use_abstract_rerank: Mapped[bool] = mapped_column(Boolean, default=True)
    min_score: Mapped[int] = mapped_column(Integer, default=6)
    auto_tag: Mapped[str] = mapped_column(String(64), default="")
    model_used: Mapped[str] = mapped_column(String(128), default="")

    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    stage: Mapped[str] = mapped_column(String(64), default="queued")
    total_candidates: Mapped[int] = mapped_column(Integer, default=0)
    stage1_matched: Mapped[int] = mapped_column(Integer, default=0)
    final_matched: Mapped[int] = mapped_column(Integer, default=0)
    log_message: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TopicScreeningResult(Base):
    __tablename__ = "topic_screening_results"
    __table_args__ = (
        UniqueConstraint("run_id", "paper_id", name="uq_screening_run_paper"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(Integer, index=True)
    paper_id: Mapped[int] = mapped_column(Integer, index=True)
    score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

