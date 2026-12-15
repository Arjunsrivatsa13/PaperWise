from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.core.security import get_current_user
from app.database import get_db
from app.models.models import Document, PaperComparison, ResearchWorkspace, User
from app.schemas.comparison import ComparisonCreateRequest, ComparisonResponse
from app.services.comparison_engine import ComparisonEngineService, export_comparison_markdown
from app.services.llm.base import LLMConfigurationError, LLMProviderError
from app.services.llm.engine import get_llm_engine

router = APIRouter(prefix="/api/comparison", tags=["Multi-Paper Comparison"])
_llm_limiter = SlidingWindowRateLimiter(max_requests=get_settings().LLM_RATE_LIMIT_PER_MINUTE, window_seconds=60)


@router.post("/create", response_model=ComparisonResponse, status_code=status.HTTP_201_CREATED)
async def create_comparison(
    payload: ComparisonCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _llm_limiter.check(client_key_from_request(request, current_user.id))
    ws = (
        db.query(ResearchWorkspace)
        .filter(ResearchWorkspace.id == payload.workspace_id, ResearchWorkspace.user_id == current_user.id)
        .first()
    )
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    docs = (
        db.query(Document)
        .filter(
            Document.id.in_(payload.document_ids),
            Document.user_id == current_user.id,
            Document.workspace_id == ws.id,
            Document.processing_status == "completed",
        )
        .all()
    )
    if len(docs) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least 2 completed documents belonging to this workspace.",
        )

    service = ComparisonEngineService(get_llm_engine())
    try:
        comp = await service.create_comparison(
            db=db,
            user_id=current_user.id,
            workspace_id=ws.id,
            documents=docs,
            title=payload.title,
        )
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    return ComparisonResponse.model_validate(comp)


@router.get("", response_model=List[ComparisonResponse])
def list_comparisons(
    workspace_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PaperComparison).filter(PaperComparison.user_id == current_user.id)
    if workspace_id:
        query = query.filter(PaperComparison.workspace_id == workspace_id)
    rows = query.order_by(PaperComparison.created_at.desc()).all()
    return [ComparisonResponse.model_validate(r) for r in rows]


@router.get("/{comparison_id}", response_model=ComparisonResponse)
def get_comparison(
    comparison_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = (
        db.query(PaperComparison)
        .filter(PaperComparison.id == comparison_id, PaperComparison.user_id == current_user.id)
        .first()
    )
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comparison not found.")
    return ComparisonResponse.model_validate(comp)


@router.get("/{comparison_id}/export")
def export_comparison(
    comparison_id: str,
    format: str = Query("markdown", pattern="^(markdown|json)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = (
        db.query(PaperComparison)
        .filter(PaperComparison.id == comparison_id, PaperComparison.user_id == current_user.id)
        .first()
    )
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comparison not found.")

    if format == "json":
        return ComparisonResponse.model_validate(comp)

    md = export_comparison_markdown(comp)
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="comparison_{comp.id[:8]}.md"'},
    )


@router.delete("/{comparison_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comparison(
    comparison_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = (
        db.query(PaperComparison)
        .filter(PaperComparison.id == comparison_id, PaperComparison.user_id == current_user.id)
        .first()
    )
    if not comp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comparison not found.")
    db.delete(comp)
    db.commit()
    return None
