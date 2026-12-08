import asyncio
import json
import httpx
from sqlalchemy import select

from app.adapters.cvf import fetch_cvf_abstract
from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import Paper, TopicScreeningResult, TopicScreeningRun, utcnow
from app.services.llm_service import llm_service


STAGE1_SYSTEM_PROMPT = (
    "You are an expert academic paper screener. Given a user's research topic and a numbered list of "
    "paper IDs with titles, identify all papers that are plausibly relevant to the topic. "
    "Prefer high recall in this first pass so relevant papers are not missed. "
    'Return ONLY valid JSON in the format: {"matched_ids": [1, 2, 3]}'
)

STAGE2_SYSTEM_PROMPT = (
    "You are an expert academic reviewer. Given a user's research topic and a list of candidate papers "
    "(with title and abstract if available), score each paper's relevance from 0 to 10 "
    "(10 = core match directly addressing the topic, 7-9 = strongly relevant, 4-6 = partially related, 0-3 = unrelated) "
    "and write a concise 1-sentence reason in Chinese explaining the relevance. "
    'Return ONLY valid JSON in the format: {"results": [{"id": 123, "score": 8, "reason": "..."}]}'
)


async def enrich_missing_abstracts(
    paper_ids: list[int],
    concurrency: int = 6,
) -> tuple[int, int]:
    """Fetch and store missing abstracts from CVF detail pages concurrently. Returns (enriched, failed)."""
    db = SessionLocal()
    try:
        papers = db.scalars(select(Paper).where(Paper.id.in_(paper_ids))).all()
        targets = [(p.id, p.detail_url) for p in papers if not (p.abstract or "").strip() and p.detail_url]
    finally:
        db.close()

    if not targets:
        return 0, 0

    sem = asyncio.Semaphore(max(1, concurrency))
    enriched = 0
    failed = 0

    async with httpx.AsyncClient(
        timeout=settings.http_timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": "AcademicHub/0.1"},
    ) as client:

        async def worker(pid: int, url: str) -> None:
            nonlocal enriched, failed
            async with sem:
                try:
                    abstract = await fetch_cvf_abstract(client, url)
                    if abstract:
                        sdb = SessionLocal()
                        try:
                            p = sdb.get(Paper, pid)
                            if p:
                                p.abstract = abstract
                                sdb.commit()
                                enriched += 1
                        finally:
                            sdb.close()
                    else:
                        failed += 1
                except Exception:
                    failed += 1

        await asyncio.gather(*(worker(pid, url) for pid, url in targets))

    return enriched, failed


class TopicScreener:
    """Runs two-stage LLM topic screening (title triage -> abstract enrichment -> deep scoring)."""

    def __init__(self) -> None:
        self._tasks: dict[int, asyncio.Task] = {}

    def start_run(self, run_id: int) -> None:
        task = asyncio.create_task(self._execute_run(run_id))
        self._tasks[run_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(run_id, None))

    async def _execute_run(self, run_id: int) -> None:
        db = SessionLocal()
        try:
            run = db.get(TopicScreeningRun, run_id)
            if not run:
                return
            cfg = llm_service.load_config()
            if not cfg.configured:
                run.status = "failed"
                run.stage = "failed"
                run.finished_at = utcnow()
                run.log_message = "大模型 API 尚未配置，请先在“云盘与设置”中配置 Base URL、模型名与 API Key。"
                db.commit()
                return

            run.status = "running"
            run.stage = "stage1_title_triage"
            run.model_used = cfg.model

            stmt = select(Paper)
            if run.venue:
                stmt = stmt.where(Paper.venue == run.venue.upper())
            if run.year is not None:
                stmt = stmt.where(Paper.year == run.year)
            if run.scope == "not_synced":
                stmt = stmt.where(Paper.sync_status != "synced")
            elif run.scope == "synced":
                stmt = stmt.where(Paper.sync_status == "synced")

            candidates = db.scalars(stmt.order_by(Paper.year.desc(), Paper.id.desc())).all()
            run.total_candidates = len(candidates)
            if not candidates:
                run.status = "completed"
                run.stage = "done"
                run.finished_at = utcnow()
                run.log_message = "当前筛选范围内没有可分析的论文，请先在“采集任务”中导入元数据。"
                db.commit()
                return

            run.log_message = f"第一阶段：正在用 {cfg.model} 初筛 {len(candidates)} 篇论文标题..."
            db.commit()

            topic = run.topic
            use_abstract_rerank = run.use_abstract_rerank
            min_score = run.min_score
            auto_tag = run.auto_tag.strip()
            candidate_pairs = [(p.id, p.title) for p in candidates]
        finally:
            db.close()

        try:
            # Stage 1: Fast Title Triage in batches of 50
            matched_ids: list[int] = []
            batch_size = 50
            for idx in range(0, len(candidate_pairs), batch_size):
                batch = candidate_pairs[idx : idx + batch_size]
                lines = [f"{pid}: {title}" for pid, title in batch]
                user_prompt = (
                    f"Research Topic:\n{topic}\n\n"
                    f"Papers (ID: Title):\n" + "\n".join(lines)
                )
                data = await llm_service.chat_json(STAGE1_SYSTEM_PROMPT, user_prompt, temperature=0.1)
                raw_ids = data.get("matched_ids", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                valid_batch_ids = {pid for pid, _ in batch}
                for raw_id in raw_ids:
                    try:
                        pid_int = int(raw_id)
                        if pid_int in valid_batch_ids and pid_int not in matched_ids:
                            matched_ids.append(pid_int)
                    except (TypeError, ValueError):
                        continue

                self._update_run(
                    run_id,
                    stage1_matched=len(matched_ids),
                    log_message=f"第一阶段初筛进度：{min(idx + batch_size, len(candidate_pairs))}/{len(candidate_pairs)} 篇，已初筛命中 {len(matched_ids)} 篇...",
                )
                if idx + batch_size < len(candidate_pairs):
                    await asyncio.sleep(1.0)

            if not matched_ids:
                self._update_run(
                    run_id,
                    status="completed",
                    stage="done",
                    stage1_matched=0,
                    final_matched=0,
                    finished_at=utcnow(),
                    log_message="第一阶段未发现与该主题相关的论文，可尝试放宽主题描述。",
                )
                return

            # Optional Abstract Enrichment for Stage 1 matches
            if use_abstract_rerank:
                self._update_run(
                    run_id,
                    stage="enriching_abstracts",
                    log_message=f"正在为初筛命中的 {len(matched_ids)} 篇论文自动补全官方摘要...",
                )
                enriched, _ = await enrich_missing_abstracts(matched_ids, concurrency=6)
                self._update_run(
                    run_id,
                    stage="stage2_deep_scoring",
                    log_message=f"摘要补全完成（新增 {enriched} 篇），开始第二阶段精排打分...",
                )
            else:
                self._update_run(
                    run_id,
                    stage="stage2_deep_scoring",
                    log_message=f"开始第二阶段精排打分（共 {len(matched_ids)} 篇候选）...",
                )

            # Load matched papers (with newly enriched abstracts)
            db = SessionLocal()
            try:
                matched_papers = db.scalars(select(Paper).where(Paper.id.in_(matched_ids))).all()
                paper_map = {p.id: p for p in matched_papers}
            finally:
                db.close()

            # Stage 2: Deep scoring in batches of 15
            scored_items: list[tuple[int, int, str]] = []
            s2_batch_size = 15
            ordered_ids = [pid for pid in matched_ids if pid in paper_map]

            for idx in range(0, len(ordered_ids), s2_batch_size):
                batch_ids = ordered_ids[idx : idx + s2_batch_size]
                blocks = []
                for pid in batch_ids:
                    p = paper_map[pid]
                    abs_snippet = (p.abstract or "").strip()[:1200]
                    block = f"ID: {pid}\nTitle: {p.title}"
                    if abs_snippet:
                        block += f"\nAbstract: {abs_snippet}"
                    blocks.append(block)

                user_prompt = (
                    f"Research Topic:\n{topic}\n\n"
                    f"Candidate Papers:\n\n" + "\n---\n".join(blocks)
                )
                data = await llm_service.chat_json(STAGE2_SYSTEM_PROMPT, user_prompt, temperature=0.1)
                items = data.get("results", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                valid_set = set(batch_ids)
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    try:
                        pid_int = int(item.get("id"))
                        score_int = max(0, min(10, int(item.get("score", 0))))
                    except (TypeError, ValueError):
                        continue
                    if pid_int in valid_set:
                        reason = str(item.get("reason", "")).strip()[:500]
                        scored_items.append((pid_int, score_int, reason))

                self._update_run(
                    run_id,
                    log_message=f"第二阶段精排进度：{min(idx + s2_batch_size, len(ordered_ids))}/{len(ordered_ids)} 篇...",
                )
                if idx + s2_batch_size < len(ordered_ids):
                    await asyncio.sleep(1.0)

            # Save results & apply auto_tag for papers >= min_score
            db = SessionLocal()
            try:
                final_count = 0
                for pid_int, score_int, reason in scored_items:
                    db.add(
                        TopicScreeningResult(
                            run_id=run_id,
                            paper_id=pid_int,
                            score=score_int,
                            reason=reason,
                        )
                    )
                    if score_int >= min_score:
                        final_count += 1
                        if auto_tag:
                            p = db.get(Paper, pid_int)
                            if p:
                                try:
                                    tags = json.loads(p.tags_json or "[]")
                                except json.JSONDecodeError:
                                    tags = []
                                if auto_tag not in tags:
                                    tags.append(auto_tag)
                                    p.tags_json = json.dumps(tags, ensure_ascii=False)

                run = db.get(TopicScreeningRun, run_id)
                if run:
                    run.status = "completed"
                    run.stage = "done"
                    run.final_matched = final_count
                    run.finished_at = utcnow()
                    run.log_message = (
                        f"筛选完成：初筛 {len(matched_ids)} 篇，精排达到 {min_score} 分以上共 {final_count} 篇。"
                    )
                db.commit()
            finally:
                db.close()

        except Exception as exc:
            self._update_run(
                run_id,
                status="failed",
                stage="failed",
                finished_at=utcnow(),
                log_message=f"AI 筛选失败：{str(exc)[:600]}",
            )

    def _update_run(self, run_id: int, **kwargs) -> None:
        db = SessionLocal()
        try:
            run = db.get(TopicScreeningRun, run_id)
            if run:
                for k, v in kwargs.items():
                    setattr(run, k, v)
                db.commit()
        finally:
            db.close()


topic_screener = TopicScreener()
