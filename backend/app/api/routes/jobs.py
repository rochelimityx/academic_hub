from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.registry import get_adapter
from app.db.database import get_db
from app.db.models import SyncJob
from app.schemas.paper import SyncJobCreate, SyncJobOut
from app.services.sync_manager import sync_manager


router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[SyncJobOut])
def list_jobs(db: Session = Depends(get_db)) -> list[SyncJobOut]:
    rows = db.scalars(select(SyncJob).order_by(SyncJob.id.desc()).limit(50)).all()
    return [SyncJobOut.model_validate(r, from_attributes=True) for r in rows]


@router.get("/{job_id}", response_model=SyncJobOut)
def get_job(job_id: int, db: Session = Depends(get_db)) -> SyncJobOut:
    job = db.get(SyncJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return SyncJobOut.model_validate(job, from_attributes=True)


@router.post("", response_model=SyncJobOut, status_code=201)
async def create_job(payload: SyncJobCreate, db: Session = Depends(get_db)) -> SyncJobOut:
    try:
        adapter = get_adapter(payload.venue)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = SyncJob(
        venue=adapter.venue_key,
        year=payload.year,
        mode=payload.mode,
        include_abstracts=payload.include_abstracts,
        limit_count=payload.limit_count,
        status="queued",
        log_message=f"Queued {adapter.venue_key} {payload.year} ({payload.mode})",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    sync_manager.start_job(job.id)
    return SyncJobOut.model_validate(job, from_attributes=True)


@router.post("/{job_id}/cancel", response_model=SyncJobOut)
def cancel_job(job_id: int, db: Session = Depends(get_db)) -> SyncJobOut:
    job = db.get(SyncJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    cancelled = sync_manager.request_cancel(job_id)
    if cancelled:
        job.log_message = "Cancellation requested..."
        db.commit()
        db.refresh(job)
    return SyncJobOut.model_validate(job, from_attributes=True)
