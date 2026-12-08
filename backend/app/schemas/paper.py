from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


SyncStatus = Literal["metadata_only", "pending", "downloading", "uploading", "synced", "failed"]
ReadStatus = Literal["unread", "reading", "done"]
JobMode = Literal["metadata_only", "download_and_sync"]


class PaperOut(BaseModel):
    id: int
    venue: str
    year: int
    external_id: str
    title: str
    authors: list[str]
    abstract: str
    detail_url: str
    pdf_url: str
    supp_url: str
    bibtex: str
    version_type: str
    sync_status: str
    drive_file_id: str
    drive_web_view_link: str
    file_size_bytes: int | None
    sha256: str
    error_message: str
    read_status: str
    starred: bool
    tags: list[str]
    notes: str
    created_at: datetime
    updated_at: datetime


class PaperListResponse(BaseModel):
    items: list[PaperOut]
    total: int
    page: int
    page_size: int


class PaperUpdate(BaseModel):
    read_status: ReadStatus | None = None
    starred: bool | None = None
    tags: list[str] | None = None
    notes: str | None = None


class VenueYearCount(BaseModel):
    venue: str
    year: int
    total: int
    synced: int
    failed: int


class LibraryStats(BaseModel):
    total_papers: int
    synced_papers: int
    failed_papers: int
    starred_papers: int
    by_venue_year: list[VenueYearCount]


class SyncJobCreate(BaseModel):
    venue: str = Field(..., examples=["CVPR"])
    year: int = Field(..., ge=2013, le=2030, examples=[2024])
    mode: JobMode = "metadata_only"
    include_abstracts: bool = False
    limit_count: int | None = Field(default=None, ge=1, le=10000)


class SyncJobOut(BaseModel):
    id: int
    venue: str
    year: int
    mode: str
    include_abstracts: bool = False
    limit_count: int | None
    status: str
    total_papers: int
    processed_papers: int
    synced_papers: int
    failed_papers: int
    log_message: str
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None


class VenueInfo(BaseModel):
    key: str
    name: str
    adapter: str
    description: str
    recommended_years: list[int]
    supports_camera_ready: bool = True


class DriveStatusOut(BaseModel):
    credentials_present: bool
    connected: bool
    account_email: str | None = None
    root_folder: str
    credentials_path: str
    redirect_uri: str
    error: str | None = None


class BatchSyncRequest(BaseModel):
    paper_ids: list[int] = Field(..., min_length=1, max_length=2000)


class EnrichAbstractsRequest(BaseModel):
    paper_ids: list[int] | None = None
    venue: str | None = None
    year: int | None = None
    limit: int = Field(default=50, ge=1, le=500)


class EnrichAbstractsResponse(BaseModel):
    requested: int
    enriched: int
    failed: int


class LLMConfigOut(BaseModel):
    configured: bool
    base_url: str
    model: str
    api_key_masked: str


class LLMConfigUpdate(BaseModel):
    base_url: str = Field(..., min_length=4)
    model: str = Field(..., min_length=1)
    api_key: str | None = None  # None or empty keeps existing saved key


class LLMTestResponse(BaseModel):
    ok: bool
    model: str
    reply: str = ""
    error: str = ""


class TopicScreenCreate(BaseModel):
    topic: str = Field(..., min_length=2, max_length=1000)
    venue: str | None = None
    year: int | None = None
    scope: Literal["all", "not_synced", "synced"] = "all"
    use_abstract_rerank: bool = True
    min_score: int = Field(default=6, ge=1, le=10)
    auto_tag: str | None = Field(default=None, max_length=64)


class TopicScreeningResultItem(BaseModel):
    paper_id: int
    score: int
    reason: str
    paper: PaperOut


class TopicScreeningRunOut(BaseModel):
    id: int
    topic: str
    venue: str
    year: int | None
    scope: str
    use_abstract_rerank: bool
    min_score: int
    auto_tag: str
    model_used: str
    status: str
    stage: str
    total_candidates: int
    stage1_matched: int
    final_matched: int
    log_message: str
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None


class TopicScreeningRunDetail(TopicScreeningRunOut):
    results: list[TopicScreeningResultItem] = Field(default_factory=list)

