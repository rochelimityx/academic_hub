import asyncio
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import Paper
from app.schemas.paper import (
    LibraryStats,
    PaperListResponse,
    PaperOut,
    PaperUpdate,
    VenueYearCount,
)
from app.services.drive_service import drive_service
from app.services.sync_manager import sync_manager


router = APIRouter(prefix="/papers", tags=["papers"])


def _to_paper_out(p: Paper) -> PaperOut:
    try:
        authors = json.loads(p.authors_json or "[]")
    except json.JSONDecodeError:
        authors = []
    try:
        tags = json.loads(p.tags_json or "[]")
    except json.JSONDecodeError:
        tags = []

    return PaperOut(
        id=p.id,
        venue=p.venue,
        year=p.year,
        external_id=p.external_id,
        title=p.title,
        authors=authors,
        abstract=p.abstract,
        detail_url=p.detail_url,
        pdf_url=p.pdf_url,
        supp_url=p.supp_url,
        bibtex=p.bibtex,
        version_type=p.version_type,
        sync_status=p.sync_status,
        drive_file_id=p.drive_file_id,
        drive_web_view_link=p.drive_web_view_link,
        file_size_bytes=p.file_size_bytes,
        sha256=p.sha256,
        error_message=p.error_message,
        read_status=p.read_status,
        starred=p.starred,
        tags=tags,
        notes=p.notes,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("", response_model=PaperListResponse)
def list_papers(
    q: str | None = Query(default=None, description="Search title, authors, or notes"),
    venue: str | None = Query(default=None),
    year: int | None = Query(default=None),
    sync_status: str | None = Query(default=None),
    read_status: str | None = Query(default=None),
    starred: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaperListResponse:
    stmt = select(Paper)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Paper.title.ilike(pattern),
                Paper.authors_json.ilike(pattern),
                Paper.abstract.ilike(pattern),
                Paper.notes.ilike(pattern),
                Paper.tags_json.ilike(pattern),
            )
        )
    if venue:
        stmt = stmt.where(Paper.venue == venue.strip().upper())
    if year is not None:
        stmt = stmt.where(Paper.year == year)
    if sync_status:
        stmt = stmt.where(Paper.sync_status == sync_status)
    if read_status:
        stmt = stmt.where(Paper.read_status == read_status)
    if starred is not None:
        stmt = stmt.where(Paper.starred == starred)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Paper.year.desc(), Paper.starred.desc(), Paper.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaperListResponse(
        items=[_to_paper_out(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=LibraryStats)
def get_library_stats(db: Session = Depends(get_db)) -> LibraryStats:
    total = db.scalar(select(func.count(Paper.id))) or 0
    synced = db.scalar(select(func.count(Paper.id)).where(Paper.sync_status == "synced")) or 0
    failed = db.scalar(select(func.count(Paper.id)).where(Paper.sync_status == "failed")) or 0
    starred = db.scalar(select(func.count(Paper.id)).where(Paper.starred.is_(True))) or 0

    grouped = db.execute(
        select(
            Paper.venue,
            Paper.year,
            func.count(Paper.id).label("total"),
            func.sum(func.iif(Paper.sync_status == "synced", 1, 0)).label("synced"),
            func.sum(func.iif(Paper.sync_status == "failed", 1, 0)).label("failed"),
        )
        .group_by(Paper.venue, Paper.year)
        .order_by(Paper.year.desc(), Paper.venue.asc())
    ).all()

    by_vy = [
        VenueYearCount(
            venue=row.venue,
            year=row.year,
            total=int(row.total or 0),
            synced=int(row.synced or 0),
            failed=int(row.failed or 0),
        )
        for row in grouped
    ]
    return LibraryStats(
        total_papers=total,
        synced_papers=synced,
        failed_papers=failed,
        starred_papers=starred,
        by_venue_year=by_vy,
    )


@router.patch("/{paper_id}", response_model=PaperOut)
def update_paper(paper_id: int, payload: PaperUpdate, db: Session = Depends(get_db)) -> PaperOut:
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    if payload.read_status is not None:
        paper.read_status = payload.read_status
    if payload.starred is not None:
        paper.starred = payload.starred
    if payload.tags is not None:
        paper.tags_json = json.dumps(payload.tags, ensure_ascii=False)
    if payload.notes is not None:
        paper.notes = payload.notes

    db.commit()
    db.refresh(paper)
    return _to_paper_out(paper)


@router.post("/{paper_id}/sync", response_model=PaperOut)
async def sync_single_paper(paper_id: int) -> PaperOut:
    try:
        paper = await sync_manager.sync_single_paper(paper_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _to_paper_out(paper)


@router.get("/{paper_id}/pdf")
async def stream_paper_pdf(paper_id: int, db: Session = Depends(get_db)) -> Response:
    paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    pdf_bytes: bytes | None = None
    if paper.drive_file_id and drive_service.is_connected():
        try:
            pdf_bytes = await asyncio.to_thread(drive_service.download_pdf_bytes, paper.drive_file_id)
        except Exception:
            pdf_bytes = None

    if pdf_bytes is None:
        if not paper.pdf_url:
            raise HTTPException(status_code=404, detail="No PDF source available for this paper")
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            resp = await client.get(paper.pdf_url)
            if resp.status_code != 200:
                raise HTTPException(status_code=502, detail="Failed to fetch PDF from upstream source")
            pdf_bytes = resp.content

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{paper.external_id}.pdf"',
            "Cache-Control": "private, max-age=3600",
        },
    )
