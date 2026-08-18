"""DeepResearch endpoints for evidence-based literature reviews."""

import json
import logging
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.database import get_db
from core.redis_client import cache
from models.knowledge import KnowledgeBase
from models.literature import ReviewProject
from models.user import User
from router.auth_router import get_current_user_required
from service.checkpoint_service import get_checkpoint_service
from service.deep_research_v2.service import DeepResearchV2Service

logger = logging.getLogger("LiteratureReviewResearch")
router = APIRouter(prefix="/research", tags=["literature-deep-research"])
CANCEL_KEY_PREFIX = "literature-review:cancel:"


class ResearchRequest(BaseModel):
    """Configuration for a reproducible literature-review run."""

    query: str = Field(min_length=3)
    session_id: Optional[str] = None
    project_id: Optional[str] = None
    max_iterations: int = Field(3, ge=1, le=5)
    search_modes: List[Literal["web", "local"]] = Field(default_factory=lambda: ["web"])
    knowledge_base_ids: List[str] = Field(default_factory=list)
    academic_sources: List[Literal["openalex", "crossref", "arxiv", "pubmed"]] = Field(default_factory=lambda: ["openalex", "crossref"])
    review_type: Literal["narrative", "scoping", "systematic"] = "narrative"
    year_from: Optional[int] = None
    year_to: Optional[int] = None
    languages: List[str] = Field(default_factory=lambda: ["zh", "en"])
    citation_style: Literal["gbt7714", "apa", "ieee", "vancouver"] = "gbt7714"
    inclusion_criteria: List[str] = Field(default_factory=list)
    exclusion_criteria: List[str] = Field(default_factory=list)

    model_config = {"json_schema_extra": {"example": {
        "query": "生成式人工智能辅助学习的有效性、作用机制与研究空白",
        "search_modes": ["web", "local"],
        "academic_sources": ["openalex", "crossref"],
        "review_type": "systematic",
        "citation_style": "gbt7714",
    }}}


def _event(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


def _owned_checkpoint(session_id: str, user: User):
    info = get_checkpoint_service().get_checkpoint_info(session_id)
    if info and info.get("user_id") and str(info["user_id"]) != str(user.id):
        raise HTTPException(status_code=404, detail="研究任务不存在")
    return info


@router.post("/stream")
async def stream_research(
    request: ResearchRequest,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Run the literature-review workflow and stream progress as SSE."""
    project = None
    if request.project_id:
        project = db.query(ReviewProject).filter(
            ReviewProject.id == request.project_id,
            ReviewProject.user_id == current_user.id,
        ).first()
        if not project:
            raise HTTPException(status_code=404, detail="综述项目不存在")

    knowledge_bases = []
    if request.knowledge_base_ids:
        knowledge_bases = db.query(KnowledgeBase).filter(
            KnowledgeBase.user_id == current_user.id,
            KnowledgeBase.id.in_(request.knowledge_base_ids),
        ).all()
        if len(knowledge_bases) != len(set(request.knowledge_base_ids)):
            raise HTTPException(status_code=400, detail="存在无效或无权访问的本地文献库")

    search_local = "local" in request.search_modes
    if search_local and not knowledge_bases:
        raise HTTPException(status_code=400, detail="启用本地检索时必须选择至少一个文献库")

    if project:
        config = project.config or {}
        review_type = project.review_type
        inclusion = request.inclusion_criteria or config.get("inclusion_criteria", [])
        exclusion = request.exclusion_criteria or config.get("exclusion_criteria", [])
        project.status = "researching"
        db.commit()
    else:
        review_type = request.review_type
        inclusion = request.inclusion_criteria
        exclusion = request.exclusion_criteria

    service = DeepResearchV2Service(max_iterations=request.max_iterations)

    async def generate():
        try:
            async for event in service.research(
                query=request.query,
                session_id=request.session_id,
                user_id=str(current_user.id),
                search_web="web" in request.search_modes,
                search_local=search_local,
                knowledge_base_ids=request.knowledge_base_ids,
                knowledge_base_names=[kb.name for kb in knowledge_bases],
                academic_sources=request.academic_sources,
                review_type=review_type,
                year_from=request.year_from,
                year_to=request.year_to,
                languages=request.languages,
                citation_style=request.citation_style,
                inclusion_criteria=inclusion,
                exclusion_criteria=exclusion,
            ):
                yield event
        except Exception as exc:
            logger.exception("Literature review research failed")
            yield f"data: {_event({'type': 'error', 'content': str(exc)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/cancel/{session_id}")
async def cancel_research(session_id: str, current_user: User = Depends(get_current_user_required)):
    _owned_checkpoint(session_id, current_user)
    cache.set(f"{CANCEL_KEY_PREFIX}{session_id}", {"cancelled": True}, expire=300)
    return {"success": True, "message": "已请求停止文献研究任务"}


@router.get("/checkpoint/{session_id}")
async def get_checkpoint(session_id: str, current_user: User = Depends(get_current_user_required)):
    info = _owned_checkpoint(session_id, current_user)
    return {"success": bool(info), "checkpoint": info, "message": None if info else "未找到研究检查点"}


@router.get("/checkpoint/{session_id}/full")
async def get_full_checkpoint(session_id: str, current_user: User = Depends(get_current_user_required)):
    _owned_checkpoint(session_id, current_user)
    data = get_checkpoint_service().load_full_checkpoint(session_id)
    return {"success": bool(data), "checkpoint": data, "message": None if data else "未找到研究检查点"}


@router.get("/checkpoints")
async def list_checkpoints(
    status: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user_required),
):
    items = get_checkpoint_service().list_checkpoints(status=status, limit=limit)
    items = [item for item in items if not item.get("user_id") or str(item["user_id"]) == str(current_user.id)]
    return {"success": True, "checkpoints": items, "total": len(items)}


@router.delete("/checkpoint/{session_id}")
async def delete_checkpoint(session_id: str, current_user: User = Depends(get_current_user_required)):
    _owned_checkpoint(session_id, current_user)
    deleted = get_checkpoint_service().delete_checkpoint(session_id)
    return {"success": deleted, "message": "研究检查点已删除" if deleted else "未找到研究检查点"}


@router.post("/resume/{session_id}")
async def resume_research(session_id: str, current_user: User = Depends(get_current_user_required)):
    info = _owned_checkpoint(session_id, current_user)
    if not info:
        raise HTTPException(status_code=404, detail="未找到研究检查点")
    if info.get("status") == "completed":
        raise HTTPException(status_code=409, detail="该文献研究任务已经完成")

    service = DeepResearchV2Service()

    async def generate():
        try:
            async for event in service.research(
                query=info.get("query", ""),
                session_id=session_id,
                user_id=str(current_user.id),
                resume=True,
            ):
                yield event
        except Exception as exc:
            yield f"data: {_event({'type': 'error', 'content': str(exc)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
