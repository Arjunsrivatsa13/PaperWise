from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.core.security import get_current_user
from app.database import get_db
from app.models.models import Document, LiteratureReview, ResearchWorkspace, User
from app.schemas.literature import (
    LITERATURE_SECTION_KEYS,
    LiteratureGenerateRequest,
    LiteratureReviewResponse,
    LiteratureSectionRegenerateRequest,
    LiteratureUpdateRequest,
)
from app.services.literature_review import (
    LiteratureReviewService,
    export_literature_docx,
    export_literature_pdf,
)
from app.services.llm.base import LLMConfigurationError, LLMProviderError
from app.services.llm.engine import get_llm_engine

router = APIRouter(prefix="/api/literature", tags=["Literature Review"])
_llm_limiter = SlidingWindowRateLimiter(max_requests=get_settings().LLM_RATE_LIMIT_PER_MINUTE, window_seconds=60)


@router.post("/generate", response_model=LiteratureReviewResponse, status_code=status.HTTP_201_CREATED)
async def generate_literature_review(
    payload: LiteratureGenerateRequest,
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
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least 1 completed document in this workspace.",
        )

    service = LiteratureReviewService(get_llm_engine())
    try:
        review = await service.generate_review(
            db=db,
            user_id=current_user.id,
            workspace_id=ws.id,
            documents=docs,
            topic=payload.topic,
            scope=payload.scope,
            organization_style=payload.organization_style,
        )
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    return LiteratureReviewResponse.model_validate(review)


@router.get("", response_model=List[LiteratureReviewResponse])
def list_literature_reviews(
    workspace_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(LiteratureReview).filter(LiteratureReview.user_id == current_user.id)
    if workspace_id:
        query = query.filter(LiteratureReview.workspace_id == workspace_id)
    rows = query.order_by(LiteratureReview.created_at.desc()).all()
    return [LiteratureReviewResponse.model_validate(r) for r in rows]


@router.get("/{review_id}", response_model=LiteratureReviewResponse)
def get_literature_review(
    review_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = (
        db.query(LiteratureReview)
        .filter(LiteratureReview.id == review_id, LiteratureReview.user_id == current_user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Literature review not found.")
    return LiteratureReviewResponse.model_validate(review)


@router.put("/{review_id}", response_model=LiteratureReviewResponse)
def update_literature_review(
    review_id: str,
    payload: LiteratureUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = (
        db.query(LiteratureReview)
        .filter(LiteratureReview.id == review_id, LiteratureReview.user_id == current_user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Literature review not found.")

    if payload.title is not None:
        review.title = payload.title.strip()
    merged_sections = dict(review.sections or {})
    for key, val in payload.sections.items():
        if key in LITERATURE_SECTION_KEYS:
            merged_sections[key] = val
    review.sections = merged_sections
    db.commit()
    db.refresh(review)
    return LiteratureReviewResponse.model_validate(review)


@router.post("/{review_id}/regenerate-section", response_model=LiteratureReviewResponse)
async def regenerate_literature_section(
    review_id: str,
    payload: LiteratureSectionRegenerateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _llm_limiter.check(client_key_from_request(request, current_user.id))
    review = (
        db.query(LiteratureReview)
        .filter(LiteratureReview.id == review_id, LiteratureReview.user_id == current_user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Literature review not found.")

    docs = (
        db.query(Document)
        .filter(
            Document.id.in_(review.document_ids),
            Document.user_id == current_user.id,
            Document.processing_status == "completed",
        )
        .all()
    )
    service = LiteratureReviewService(get_llm_engine())
    try:
        updated = await service.regenerate_section(
            db=db,
            review=review,
            documents=docs,
            section_key=payload.section,
            instructions=payload.instructions,
        )
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    return LiteratureReviewResponse.model_validate(updated)


@router.get("/{review_id}/export")
def export_literature_review(
    review_id: str,
    format: str = Query("docx", pattern="^(docx|pdf)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = (
        db.query(LiteratureReview)
        .filter(LiteratureReview.id == review_id, LiteratureReview.user_id == current_user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Literature review not found.")

    if format == "pdf":
        data = export_literature_pdf(review)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="literature_review_{review.id[:8]}.pdf"'},
        )

    data = export_literature_docx(review)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="literature_review_{review.id[:8]}.docx"'},
    )


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_literature_review(
    review_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = (
        db.query(LiteratureReview)
        .filter(LiteratureReview.id == review_id, LiteratureReview.user_id == current_user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Literature review not found.")
    db.delete(review)
    db.commit()
    return None
