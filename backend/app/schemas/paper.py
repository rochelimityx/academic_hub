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
    limit_count: int | None = Field(default=None, ge=1, le=10000)


class SyncJobOut(BaseModel):
    id: int
    venue: str
    year: int
    mode: str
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
