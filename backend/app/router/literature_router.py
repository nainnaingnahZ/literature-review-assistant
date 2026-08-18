"""Academic search, review projects, screening, evidence matrix and citation export APIs."""

from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.database import get_db
from models.literature import EvidenceItem, ReviewCandidate, ReviewProject, ScholarlyWork
from models.user import User
from router.auth_router import get_current_user_required
from service.academic_search_service import AcademicSearchService, ScholarlyRecord
from service.citation_service import build_references, export_bibtex, export_ris, export_csl_json

router = APIRouter(prefix="/literature", tags=["literature-review"])


class AcademicSearchRequest(BaseModel):
    query: str = Field(min_length=2)
    sources: List[str] = Field(default_factory=lambda: ["openalex", "crossref"])
    limit_per_source: int = Field(8, ge=1, le=50)
    year_from: Optional[int] = None
    year_to: Optional[int] = None
    languages: List[str] = Field(default_factory=lambda: ["zh", "en"])
    citation_style: str = "gbt7714"


class ProjectRequest(BaseModel):
    title: str
    research_question: str
    review_type: Literal["narrative", "scoping", "systematic"] = "narrative"
    config: Dict[str, Any] = Field(default_factory=dict)


class ProjectUpdateRequest(BaseModel):
    title: Optional[str] = None
    research_question: Optional[str] = None
    review_type: Optional[Literal["narrative", "scoping", "systematic"]] = None
    status: Optional[Literal["draft", "screening", "researching", "writing", "completed", "archived"]] = None
    config: Optional[Dict[str, Any]] = None


class CandidateRequest(BaseModel):
    work: Dict[str, Any]


class DecisionRequest(BaseModel):
    decision: Literal["pending", "included", "excluded", "maybe"]
    stage: Literal["title_abstract", "full_text"] = "title_abstract"
    exclusion_reason: Optional[str] = None


class EvidenceRequest(BaseModel):
    theme: str
    evidence_type: str = "finding"
    content: str
    quote: Optional[str] = None
    page: Optional[str] = None
    section: Optional[str] = None
    confidence: int = Field(70, ge=0, le=100)
    metadata: Dict[str, Any] = Field(default_factory=dict)


def _project_or_404(project_id: str, user: User, db: Session):
    project = db.query(ReviewProject).filter(ReviewProject.id == project_id, ReviewProject.user_id == user.id).first()
    if not project:
        raise HTTPException(404, "综述项目不存在")
    return project


def _project_payload(project: ReviewProject) -> Dict[str, Any]:
    counts = {"total": len(project.candidates), "pending": 0, "included": 0, "excluded": 0, "maybe": 0}
    evidence_count = 0
    for candidate in project.candidates:
        counts[candidate.decision] = counts.get(candidate.decision, 0) + 1
        evidence_count += len(candidate.evidence)
    return {
        "id": str(project.id), "title": project.title, "research_question": project.research_question,
        "review_type": project.review_type, "status": project.status, "config": project.config,
        "screening": counts, "evidence_count": evidence_count,
        "created_at": project.created_at.isoformat(), "updated_at": project.updated_at.isoformat(),
    }


@router.post("/search")
async def search_literature(payload: AcademicSearchRequest, _: User = Depends(get_current_user_required)):
    results = await AcademicSearchService().search(**payload.model_dump(exclude={"citation_style"}))
    return {"results": results, "references": build_references(results, payload.citation_style), "total": len(results)}


@router.post("/projects")
def create_project(payload: ProjectRequest, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = ReviewProject(user_id=user.id, **payload.model_dump())
    db.add(project); db.commit(); db.refresh(project)
    return _project_payload(project)


@router.get("/projects")
def list_projects(user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    projects = db.query(ReviewProject).filter(ReviewProject.user_id == user.id).order_by(ReviewProject.updated_at.desc()).all()
    return [_project_payload(project) for project in projects]


@router.get("/projects/{project_id}")
def get_project(project_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    return _project_payload(_project_or_404(project_id, user, db))


@router.put("/projects/{project_id}")
def update_project(project_id: str, payload: ProjectUpdateRequest, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = _project_or_404(project_id, user, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit(); db.refresh(project)
    return _project_payload(project)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = _project_or_404(project_id, user, db)
    db.delete(project); db.commit()


@router.post("/projects/{project_id}/candidates")
def add_candidate(project_id: str, payload: CandidateRequest, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = _project_or_404(project_id, user, db)
    raw = payload.work
    record = ScholarlyRecord(**{k: raw.get(k) for k in ScholarlyRecord.__dataclass_fields__ if k in raw})
    work = db.query(ScholarlyWork).filter(ScholarlyWork.canonical_key == record.canonical_key).first()
    if not work:
        work = ScholarlyWork(canonical_key=record.canonical_key, doi=record.doi, title=record.title, authors=record.authors, year=record.year, venue=record.venue, abstract=record.abstract, work_type=record.work_type, language=record.language, source_records={record.source: raw}, cited_by_count=record.cited_by_count, is_open_access=record.is_open_access, is_retracted=record.is_retracted, peer_reviewed=record.peer_reviewed)
        db.add(work); db.flush()
    candidate = db.query(ReviewCandidate).filter(ReviewCandidate.project_id == project.id, ReviewCandidate.work_id == work.id).first()
    if not candidate:
        candidate = ReviewCandidate(project_id=project.id, work_id=work.id)
        db.add(candidate); db.commit(); db.refresh(candidate)
    return {"id": str(candidate.id), "decision": candidate.decision, "work_id": str(work.id)}


@router.get("/projects/{project_id}/candidates")
def list_candidates(project_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = _project_or_404(project_id, user, db)
    return [{
        "id": str(candidate.id), "stage": candidate.stage, "decision": candidate.decision,
        "exclusion_reason": candidate.exclusion_reason, "relevance_score": candidate.relevance_score,
        "work": {"id": str(candidate.work.id), "title": candidate.work.title, "authors": candidate.work.authors,
                 "year": candidate.work.year, "venue": candidate.work.venue, "abstract": candidate.work.abstract,
                 "doi": candidate.work.doi, "work_type": candidate.work.work_type,
                 "is_retracted": candidate.work.is_retracted, "peer_reviewed": candidate.work.peer_reviewed},
        "evidence_count": len(candidate.evidence),
        "evidence": [{"id": str(e.id), "theme": e.theme, "type": e.evidence_type, "content": e.content,
                      "quote": e.quote, "page": e.page, "section": e.section, "confidence": e.confidence}
                     for e in candidate.evidence],
    } for candidate in project.candidates]


@router.put("/candidates/{candidate_id}/decision")
def decide_candidate(candidate_id: str, payload: DecisionRequest, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    candidate = db.query(ReviewCandidate).join(ReviewProject).filter(ReviewCandidate.id == candidate_id, ReviewProject.user_id == user.id).first()
    if not candidate:
        raise HTTPException(404, "候选文献不存在")
    candidate.decision = payload.decision; candidate.stage = payload.stage; candidate.exclusion_reason = payload.exclusion_reason
    db.commit()
    return {"id": str(candidate.id), "decision": candidate.decision, "stage": candidate.stage}


@router.post("/candidates/{candidate_id}/evidence")
def add_evidence(candidate_id: str, payload: EvidenceRequest, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    candidate = db.query(ReviewCandidate).join(ReviewProject).filter(ReviewCandidate.id == candidate_id, ReviewProject.user_id == user.id).first()
    if not candidate:
        raise HTTPException(404, "候选文献不存在")
    data = payload.model_dump(); metadata = data.pop("metadata")
    evidence = EvidenceItem(candidate_id=candidate.id, metadata_json=metadata, **data)
    db.add(evidence); db.commit(); db.refresh(evidence)
    return {"id": str(evidence.id), "theme": evidence.theme}


@router.delete("/evidence/{evidence_id}", status_code=204)
def delete_evidence(evidence_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    evidence = db.query(EvidenceItem).join(ReviewCandidate).join(ReviewProject).filter(
        EvidenceItem.id == evidence_id, ReviewProject.user_id == user.id
    ).first()
    if not evidence:
        raise HTTPException(404, "证据条目不存在")
    db.delete(evidence); db.commit()


@router.get("/projects/{project_id}/screening-summary")
def screening_summary(project_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    return _project_payload(_project_or_404(project_id, user, db))["screening"]


@router.get("/projects/{project_id}/evidence-matrix")
def evidence_matrix(project_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = _project_or_404(project_id, user, db)
    rows = []
    for candidate in project.candidates:
        rows.append({"candidate_id": str(candidate.id), "decision": candidate.decision, "work": {"title": candidate.work.title, "authors": candidate.work.authors, "year": candidate.work.year, "doi": candidate.work.doi}, "evidence": [{"id": str(e.id), "theme": e.theme, "type": e.evidence_type, "content": e.content, "quote": e.quote, "page": e.page, "section": e.section, "confidence": e.confidence} for e in candidate.evidence]})
    return {"project_id": str(project.id), "rows": rows}


@router.post("/export/bibtex")
def export_references(references: List[Dict[str, Any]], _: User = Depends(get_current_user_required)):
    content = export_bibtex(references)
    return Response(content, media_type="application/x-bibtex", headers={"Content-Disposition": "attachment; filename=references.bib"})


@router.post("/export/ris")
def export_references_ris(references: List[Dict[str, Any]], _: User = Depends(get_current_user_required)):
    return Response(export_ris(references), media_type="application/x-research-info-systems", headers={"Content-Disposition": "attachment; filename=references.ris"})


@router.post("/export/csl-json")
def export_references_csl(references: List[Dict[str, Any]], _: User = Depends(get_current_user_required)):
    return export_csl_json(references)


@router.get("/projects/{project_id}/export/docx")
def export_project_docx(project_id: str, user: User = Depends(get_current_user_required), db: Session = Depends(get_db)):
    project = _project_or_404(project_id, user, db)
    try:
        from docx import Document as WordDocument
        from io import BytesIO
        document = WordDocument()
        document.add_heading(project.title, 0)
        document.add_paragraph(f"研究问题：{project.research_question}")
        document.add_paragraph(f"综述类型：{project.review_type}")
        document.add_heading("候选文献与筛选决定", level=1)
        for index, candidate in enumerate(project.candidates, 1):
            document.add_heading(f"{index}. {candidate.work.title}", level=2)
            document.add_paragraph(f"作者：{', '.join(candidate.work.authors or [])}；年份：{candidate.work.year or ''}；决定：{candidate.decision}")
            if candidate.exclusion_reason:
                document.add_paragraph(f"排除理由：{candidate.exclusion_reason}")
            for evidence in candidate.evidence:
                document.add_paragraph(f"[{evidence.theme}] {evidence.content}（页码：{evidence.page or '未标注'}）", style="List Bullet")
        buffer = BytesIO(); document.save(buffer); buffer.seek(0)
        return StreamingResponse(buffer, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", headers={"Content-Disposition": "attachment; filename=review-project.docx"})
    except ImportError as exc:
        raise HTTPException(503, "Word 导出依赖 python-docx 未安装") from exc
