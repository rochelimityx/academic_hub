import asyncio
import hashlib
import json
from pathlib import Path
import httpx
from sqlalchemy import select

from app.adapters.registry import get_adapter, resolve_paper_detail
from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import Paper, SyncJob, utcnow
from app.services.drive_service import drive_service
from app.services.topic_screener import enrich_missing_abstracts


class SyncManager:
    """Coordinates conference crawling and throttled PDF -> Google Drive archival jobs."""

    def __init__(self) -> None:
        self._tasks: dict[int, asyncio.Task] = {}
        self._cancel_flags: set[int] = set()

    def start_job(self, job_id: int) -> None:
        task = asyncio.create_task(self._run_job(job_id))
        self._tasks[job_id] = task
        task.add_done_callback(lambda _: self._cleanup_task(job_id))

    def start_selected_sync_job(self, job_id: int, paper_ids: list[int]) -> None:
        task = asyncio.create_task(self._run_selected_sync(job_id, paper_ids))
        self._tasks[job_id] = task
        task.add_done_callback(lambda _: self._cleanup_task(job_id))

    def _cleanup_task(self, job_id: int) -> None:
        self._tasks.pop(job_id, None)
        self._cancel_flags.discard(job_id)

    def request_cancel(self, job_id: int) -> bool:
        if job_id in self._tasks:
            self._cancel_flags.add(job_id)
            return True
        return False

    async def sync_single_paper(self, paper_id: int) -> Paper:
        db = SessionLocal()
        try:
            paper = db.get(Paper, paper_id)
            if not paper:
                raise ValueError(f"Paper {paper_id} not found")
            if not paper.pdf_url and not paper.detail_url:
                raise ValueError("Paper does not have a valid PDF URL")
            if not drive_service.is_connected():
                raise RuntimeError("Google Drive is not connected. Please connect it in Settings first.")
        finally:
            db.close()

        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:
            await self._download_and_upload_paper(client, paper_id)

        db = SessionLocal()
        try:
            return db.get(Paper, paper_id)  # type: ignore[return-value]
        finally:
            db.close()

    async def _download_and_upload_paper(self, client: httpx.AsyncClient, paper_id: int) -> bool:
        db = SessionLocal()
        temp_path: Path | None = None
        try:
            paper = db.get(Paper, paper_id)
            if not paper:
                return False
            if paper.sync_status == "synced" and paper.drive_file_id:
                return True
            if not paper.pdf_url and paper.detail_url:
                resolved_pdf, resolved_abstract = await resolve_paper_detail(client, paper.detail_url)
                if resolved_pdf:
                    paper.pdf_url = resolved_pdf
                if resolved_abstract and not (paper.abstract or "").strip():
                    paper.abstract = resolved_abstract
                if resolved_pdf or resolved_abstract:
                    db.commit()

            if not paper.pdf_url:
                paper.sync_status = "failed"
                paper.error_message = "Missing PDF URL"
                db.commit()
                return False

            paper.sync_status = "downloading"
            paper.error_message = ""
            db.commit()

            venue = paper.venue
            year = paper.year
            external_id = paper.external_id
            title = paper.title
            pdf_url = paper.pdf_url

            resp = await client.get(pdf_url)
            resp.raise_for_status()
            content = resp.content
            if not content or len(content) < 512:
                raise RuntimeError("Downloaded PDF is unexpectedly empty or invalid")

            sha256_hex = hashlib.sha256(content).hexdigest()
            temp_path = settings.temp_dir / f"paper_{paper_id}_{sha256_hex[:12]}.pdf"
            temp_path.write_bytes(content)

            paper.sync_status = "uploading"
            paper.file_size_bytes = len(content)
            paper.sha256 = sha256_hex
            db.commit()

            upload_result = await asyncio.to_thread(
                drive_service.upload_pdf,
                temp_path,
                venue,
                year,
                external_id,
                title,
            )

            paper.drive_file_id = upload_result["file_id"]
            paper.drive_web_view_link = upload_result["web_view_link"]
            paper.sync_status = "synced"
            paper.error_message = ""
            db.commit()
            return True
        except Exception as exc:
            paper = db.get(Paper, paper_id)
            if paper:
                paper.sync_status = "failed"
                paper.error_message = str(exc)[:1000]
                db.commit()
            return False
        finally:
            if temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            db.close()

    async def _run_job(self, job_id: int) -> None:
        db = SessionLocal()
        try:
            job = db.get(SyncJob, job_id)
            if not job:
                return
            job.status = "running"
            job.log_message = f"Fetching {job.venue} {job.year} camera-ready index..."
            db.commit()

            venue = job.venue
            year = job.year
            mode = job.mode
            include_abstracts = job.include_abstracts
            limit_count = job.limit_count
        finally:
            db.close()

        try:
            adapter = get_adapter(venue)
            crawled = await adapter.fetch_papers(year=year, limit=limit_count)

            paper_ids_to_sync: list[int] = []
            db = SessionLocal()
            try:
                for item in crawled:
                    existing = db.execute(
                        select(Paper).where(
                            Paper.venue == item.venue,
                            Paper.year == item.year,
                            Paper.external_id == item.external_id,
                        )
                    ).scalar_one_or_none()

                    if existing:
                        existing.title = item.title
                        existing.authors_json = json.dumps(item.authors, ensure_ascii=False)
                        existing.detail_url = item.detail_url or existing.detail_url
                        existing.pdf_url = item.pdf_url or existing.pdf_url
                        existing.supp_url = item.supp_url or existing.supp_url
                        existing.bibtex = item.bibtex or existing.bibtex
                        if mode == "download_and_sync" and existing.sync_status != "synced":
                            existing.sync_status = "pending"
                        paper_obj = existing
                    else:
                        paper_obj = Paper(
                            venue=item.venue,
                            year=item.year,
                            external_id=item.external_id,
                            title=item.title,
                            authors_json=json.dumps(item.authors, ensure_ascii=False),
                            abstract=item.abstract,
                            detail_url=item.detail_url,
                            pdf_url=item.pdf_url,
                            supp_url=item.supp_url,
                            bibtex=item.bibtex,
                            version_type=item.version_type,
                            sync_status="pending" if mode == "download_and_sync" else "metadata_only",
                        )
                        db.add(paper_obj)
                    db.flush()
                    paper_ids_to_sync.append(paper_obj.id)

                job = db.get(SyncJob, job_id)
                if job:
                    job.total_papers = len(paper_ids_to_sync)
                    if include_abstracts and paper_ids_to_sync:
                        job.log_message = (
                            f"已导入 {len(paper_ids_to_sync)} 篇索引，正在并发抓取官方摘要..."
                        )
                    elif mode == "metadata_only":
                        job.processed_papers = len(paper_ids_to_sync)
                        job.status = "completed"
                        job.finished_at = utcnow()
                        job.log_message = f"Imported metadata for {len(paper_ids_to_sync)} {venue} {year} papers."
                    else:
                        job.log_message = (
                            f"Indexed {len(paper_ids_to_sync)} papers. Starting Google Drive PDF sync..."
                        )
                db.commit()
            finally:
                db.close()

            if include_abstracts and paper_ids_to_sync and job_id not in self._cancel_flags:
                enriched, abs_failed = await enrich_missing_abstracts(paper_ids_to_sync, concurrency=6)
                db = SessionLocal()
                try:
                    job = db.get(SyncJob, job_id)
                    if job:
                        if mode == "metadata_only":
                            job.processed_papers = len(paper_ids_to_sync)
                            job.status = "completed"
                            job.finished_at = utcnow()
                            job.log_message = (
                                f"已导入 {len(paper_ids_to_sync)} 篇 {venue} {year} 论文，"
                                f"新增补全摘要 {enriched} 篇"
                                + (f"（{abs_failed} 篇无摘要或失败）" if abs_failed else "。")
                            )
                        else:
                            job.log_message = (
                                f"摘要抓取完成（新增 {enriched} 篇），开始同步 PDF 到 Google Drive..."
                            )
                        db.commit()
                finally:
                    db.close()

            if mode == "metadata_only":
                return

            if not drive_service.is_connected():
                db = SessionLocal()
                try:
                    job = db.get(SyncJob, job_id)
                    if job:
                        job.status = "failed"
                        job.finished_at = utcnow()
                        job.log_message = (
                            "Metadata indexed, but Google Drive is not connected. "
                            "Connect Google Drive in Settings and retry."
                        )
                        db.commit()
                finally:
                    db.close()
                return

            sem = asyncio.Semaphore(max(1, settings.sync_concurrency))
            lock = asyncio.Lock()

            async with httpx.AsyncClient(
                timeout=settings.http_timeout_seconds,
                follow_redirects=True,
                headers={"User-Agent": "AcademicHub/0.1"},
            ) as client:

                async def worker(pid: int) -> None:
                    if job_id in self._cancel_flags:
                        return
                    async with sem:
                        if job_id in self._cancel_flags:
                            return
                        ok = await self._download_and_upload_paper(client, pid)
                        async with lock:
                            sdb = SessionLocal()
                            try:
                                j = sdb.get(SyncJob, job_id)
                                if j:
                                    j.processed_papers += 1
                                    if ok:
                                        j.synced_papers += 1
                                    else:
                                        j.failed_papers += 1
                                    j.log_message = (
                                        f"Syncing {venue} {year}: {j.processed_papers}/{j.total_papers} "
                                        f"(synced: {j.synced_papers}, failed: {j.failed_papers})"
                                    )
                                    sdb.commit()
                            finally:
                                sdb.close()

                await asyncio.gather(*(worker(pid) for pid in paper_ids_to_sync))

            db = SessionLocal()
            try:
                job = db.get(SyncJob, job_id)
                if job:
                    if job_id in self._cancel_flags:
                        job.status = "cancelled"
                        job.log_message = f"Cancelled after {job.processed_papers}/{job.total_papers} papers."
                    elif job.failed_papers > 0:
                        job.status = "completed_with_errors"
                        job.log_message = (
                            f"Completed with {job.failed_papers} errors "
                            f"({job.synced_papers}/{job.total_papers} synced)."
                        )
                    else:
                        job.status = "completed"
                        job.log_message = f"Successfully synced {job.synced_papers} papers to Google Drive."
                    job.finished_at = utcnow()
                    db.commit()
            finally:
                db.close()

        except Exception as exc:
            db = SessionLocal()
            try:
                job = db.get(SyncJob, job_id)
                if job:
                    job.status = "failed"
                    job.finished_at = utcnow()
                    job.log_message = f"Job failed: {str(exc)[:800]}"
                    db.commit()
            finally:
                db.close()

    async def _run_selected_sync(self, job_id: int, paper_ids: list[int]) -> None:
        unique_ids = list(dict.fromkeys(paper_ids))
        db = SessionLocal()
        try:
            job = db.get(SyncJob, job_id)
            if not job:
                return
            job.status = "running"
            job.total_papers = len(unique_ids)
            job.log_message = f"Starting Google Drive sync for {len(unique_ids)} selected papers..."
            db.commit()
        finally:
            db.close()

        if not drive_service.is_connected():
            db = SessionLocal()
            try:
                job = db.get(SyncJob, job_id)
                if job:
                    job.status = "failed"
                    job.finished_at = utcnow()
                    job.log_message = "Google Drive 未连接，请先在“云盘与设置”完成 OAuth 授权。"
                    db.commit()
            finally:
                db.close()
            return

        sem = asyncio.Semaphore(max(1, settings.sync_concurrency))
        lock = asyncio.Lock()

        async with httpx.AsyncClient(
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "AcademicHub/0.1"},
        ) as client:

            async def worker(pid: int) -> None:
                if job_id in self._cancel_flags:
                    return
                async with sem:
                    if job_id in self._cancel_flags:
                        return
                    ok = await self._download_and_upload_paper(client, pid)
                    async with lock:
                        sdb = SessionLocal()
                        try:
                            j = sdb.get(SyncJob, job_id)
                            if j:
                                j.processed_papers += 1
                                if ok:
                                    j.synced_papers += 1
                                else:
                                    j.failed_papers += 1
                                j.log_message = (
                                    f"同步选中论文：{j.processed_papers}/{j.total_papers} "
                                    f"(成功: {j.synced_papers}, 失败: {j.failed_papers})"
                                )
                                sdb.commit()
                        finally:
                            sdb.close()

            await asyncio.gather(*(worker(pid) for pid in unique_ids))

        db = SessionLocal()
        try:
            job = db.get(SyncJob, job_id)
            if job:
                if job_id in self._cancel_flags:
                    job.status = "cancelled"
                    job.log_message = f"已取消（已完成 {job.processed_papers}/{job.total_papers} 篇）。"
                elif job.failed_papers > 0:
                    job.status = "completed_with_errors"
                    job.log_message = (
                        f"同步完成但有 {job.failed_papers} 篇失败（成功 {job.synced_papers}/{job.total_papers}）。"
                    )
                else:
                    job.status = "completed"
                    job.log_message = f"已成功将 {job.synced_papers} 篇选中论文归档至 Google Drive。"
                job.finished_at = utcnow()
                db.commit()
        finally:
            db.close()


sync_manager = SyncManager()
