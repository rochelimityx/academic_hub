from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.papers import _to_paper_out
from app.db.database import get_db
from app.db.models import Paper, TopicScreeningResult, TopicScreeningRun
from app.schemas.paper import (
    LLMConfigOut,
    LLMConfigUpdate,
    LLMTestResponse,
    TopicScreenCreate,
    TopicScreeningResultItem,
    TopicScreeningRunDetail,
    TopicScreeningRunOut,
)
from app.services.llm_service import llm_service
from app.services.topic_screener import topic_screener


router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/config", response_model=LLMConfigOut)
def get_llm_config() -> LLMConfigOut:
    return LLMConfigOut(**llm_service.get_public_config())


@router.put("/config", response_model=LLMConfigOut)
def update_llm_config(payload: LLMConfigUpdate) -> LLMConfigOut:
    llm_service.save_config(
        base_url=payload.base_url,
        model=payload.model,
        api_key=payload.api_key,
    )
    return LLMConfigOut(**llm_service.get_public_config())


@router.post("/test", response_model=LLMTestResponse)
async def test_llm_connection() -> LLMTestResponse:
    result = await llm_service.test_connection()
    return LLMTestResponse(**result)


@router.post("/screen", response_model=TopicScreeningRunOut, status_code=201)
async def create_topic_screening(
    payload: TopicScreenCreate,
    db: Session = Depends(get_db),
) -> TopicScreeningRunOut:
    cfg = llm_service.load_config()
    if not cfg.configured:
        raise HTTPException(
            status_code=400,
            detail="大模型 API 尚未配置，请先在“云盘与设置”页面填写 Base URL、模型名与 API Key。",
        )

    run = TopicScreeningRun(
        topic=payload.topic.strip(),
        venue=(payload.venue or "").strip().upper(),
        year=payload.year,
        scope=payload.scope,
        use_abstract_rerank=payload.use_abstract_rerank,
        min_score=payload.min_score,
        auto_tag=(payload.auto_tag or "").strip(),
        model_used=cfg.model,
        status="queued",
        stage="queued",
        log_message="任务已排队，准备启动 AI 主题筛选...",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    topic_screener.start_run(run.id)
    return TopicScreeningRunOut.model_validate(run, from_attributes=True)


@router.get("/runs", response_model=list[TopicScreeningRunOut])
def list_screening_runs(db: Session = Depends(get_db)) -> list[TopicScreeningRunOut]:
    rows = db.scalars(select(TopicScreeningRun).order_by(TopicScreeningRun.id.desc()).limit(30)).all()
    return [TopicScreeningRunOut.model_validate(r, from_attributes=True) for r in rows]


@router.get("/runs/{run_id}", response_model=TopicScreeningRunDetail)
def get_screening_run(run_id: int, db: Session = Depends(get_db)) -> TopicScreeningRunDetail:
    run = db.get(TopicScreeningRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Screening run not found")

    res_rows = db.scalars(
        select(TopicScreeningResult)
        .where(TopicScreeningResult.run_id == run_id)
        .order_by(TopicScreeningResult.score.desc(), TopicScreeningResult.id.asc())
    ).all()

    paper_ids = [r.paper_id for r in res_rows]
    papers = db.scalars(select(Paper).where(Paper.id.in_(paper_ids))).all() if paper_ids else []
    paper_map = {p.id: p for p in papers}

    items = [
        TopicScreeningResultItem(
            paper_id=r.paper_id,
            score=r.score,
            reason=r.reason,
            paper=_to_paper_out(paper_map[r.paper_id]),
        )
        for r in res_rows
        if r.paper_id in paper_map
    ]

    base = TopicScreeningRunOut.model_validate(run, from_attributes=True)
    return TopicScreeningRunDetail(**base.model_dump(), results=items)
