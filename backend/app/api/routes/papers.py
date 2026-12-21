import asyncio
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.adapters.registry import resolve_paper_detail
from app.core.config import settings
from app.db.database import get_db
from app.db.models import Paper, SyncJob
from app.schemas.paper import (
    BatchSyncRequest,
    EnrichAbstractsRequest,
    EnrichAbstractsResponse,
    LibraryStats,
    PaperListResponse,
    PaperOut,
    PaperUpdate,
    SyncJobOut,
    VenueYearCount,
)
from app.services.drive_service import drive_service
from app.services.sync_manager import sync_manager
from app.services.topic_screener import enrich_missing_abstracts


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


@router.post("/batch-sync", response_model=SyncJobOut, status_code=201)
async def batch_sync_papers(payload: BatchSyncRequest, db: Session = Depends(get_db)) -> SyncJobOut:
    existing = db.scalars(select(Paper).where(Paper.id.in_(payload.paper_ids))).all()
    if not existing:
        raise HTTPException(status_code=404, detail="No matching papers found")

    venues = sorted({p.venue for p in existing})
    years = sorted({p.year for p in existing}, reverse=True)
    job = SyncJob(
        venue=venues[0] if len(venues) == 1 else "MIXED",
        year=years[0],
        mode="download_and_sync",
        limit_count=len(existing),
        status="queued",
        total_papers=len(existing),
        log_message=f"已创建精选同步任务，共 {len(existing)} 篇论文待归档至 Google Drive...",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    sync_manager.start_selected_sync_job(job.id, [p.id for p in existing])
    return SyncJobOut.model_validate(job, from_attributes=True)


@router.post("/enrich-abstracts", response_model=EnrichAbstractsResponse)
async def enrich_abstracts_endpoint(
    payload: EnrichAbstractsRequest,
    db: Session = Depends(get_db),
) -> EnrichAbstractsResponse:
    stmt = select(Paper.id).where(Paper.detail_url != "", or_(Paper.abstract.is_(None), Paper.abstract == ""))
    if payload.paper_ids:
        stmt = stmt.where(Paper.id.in_(payload.paper_ids))
    if payload.venue:
        stmt = stmt.where(Paper.venue == payload.venue.strip().upper())
    if payload.year is not None:
        stmt = stmt.where(Paper.year == payload.year)

    target_ids = list(db.scalars(stmt.order_by(Paper.id.desc()).limit(payload.limit)).all())
    if not target_ids:
        return EnrichAbstractsResponse(requested=0, enriched=0, failed=0)

    enriched, failed = await enrich_missing_abstracts(target_ids, concurrency=6)
    return EnrichAbstractsResponse(requested=len(target_ids), enriched=enriched, failed=failed)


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
        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            if not paper.pdf_url and paper.detail_url:
                try:
                    resolved_pdf, resolved_abstract = await resolve_paper_detail(client, paper.detail_url)
                    if resolved_pdf:
                        paper.pdf_url = resolved_pdf
                    if resolved_abstract and not (paper.abstract or "").strip():
                        paper.abstract = resolved_abstract
                    if resolved_pdf or resolved_abstract:
                        db.commit()
                except Exception:
                    pass

            if not paper.pdf_url:
                raise HTTPException(status_code=404, detail="No PDF source available for this paper")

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
