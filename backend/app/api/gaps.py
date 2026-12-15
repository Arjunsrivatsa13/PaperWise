from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.core.security import get_current_user
from app.database import get_db
from app.models.models import Document, ResearchGap, ResearchWorkspace, User
from app.schemas.gaps import GapDiscoverRequest, ResearchGapResponse
from app.services.gap_discovery import GapDiscoveryService
from app.services.llm.base import LLMConfigurationError, LLMProviderError
from app.services.llm.engine import get_llm_engine

router = APIRouter(prefix="/api/gaps", tags=["Research Gaps"])
_llm_limiter = SlidingWindowRateLimiter(max_requests=get_settings().LLM_RATE_LIMIT_PER_MINUTE, window_seconds=60)


@router.post("/discover", response_model=List[ResearchGapResponse], status_code=status.HTTP_201_CREATED)
async def discover_gaps(
    payload: GapDiscoverRequest,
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

    service = GapDiscoveryService(get_llm_engine())
    try:
        gaps = await service.discover_gaps(
            db=db,
            user_id=current_user.id,
            workspace_id=ws.id,
            documents=docs,
            focus_area=payload.focus_area,
        )
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    return [ResearchGapResponse.model_validate(g) for g in gaps]


@router.get("", response_model=List[ResearchGapResponse])
def list_gaps(
    workspace_id: Optional[str] = Query(None),
    gap_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ResearchGap).filter(ResearchGap.user_id == current_user.id)
    if workspace_id:
        query = query.filter(ResearchGap.workspace_id == workspace_id)
    if gap_type:
        query = query.filter(ResearchGap.gap_type == gap_type)
    rows = query.order_by(ResearchGap.created_at.desc()).all()
    return [ResearchGapResponse.model_validate(r) for r in rows]


@router.get("/{gap_id}", response_model=ResearchGapResponse)
def get_gap(
    gap_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    gap = (
        db.query(ResearchGap)
        .filter(ResearchGap.id == gap_id, ResearchGap.user_id == current_user.id)
        .first()
    )
    if not gap:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research gap not found.")
    return ResearchGapResponse.model_validate(gap)


@router.delete("/{gap_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_gap(
    gap_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    gap = (
        db.query(ResearchGap)
        .filter(ResearchGap.id == gap_id, ResearchGap.user_id == current_user.id)
        .first()
    )
    if not gap:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research gap not found.")
    db.delete(gap)
    db.commit()
    return None
