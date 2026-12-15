from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import logger
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.core.security import get_current_user
from app.database import get_db
from app.models.models import Document, ResearchAnalysis, User
from app.schemas.research import AnalyzeRequest, RegenerateSectionRequest, ResearchAnalysisResponse
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.llm.base import LLMConfigurationError, LLMProviderError
from app.services.llm.engine import get_llm_engine
from app.services.research_extractor import ResearchExtractorService

router = APIRouter(prefix="/api/research", tags=["Research Analysis"])
_llm_limiter = SlidingWindowRateLimiter(max_requests=get_settings().LLM_RATE_LIMIT_PER_MINUTE, window_seconds=60)


@router.post("/analyze", response_model=ResearchAnalysisResponse)
async def analyze_paper(
    payload: AnalyzeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _llm_limiter.check(client_key_from_request(request, current_user.id))
    doc = (
        db.query(Document)
        .filter(Document.id == payload.document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if doc.processing_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document must finish processing before research analysis.",
        )

    engine = get_llm_engine()
    extractor = ResearchExtractorService(engine)
    try:
        analysis = await extractor.analyze_document(db, doc, force_refresh=payload.force_refresh)
        # Populate knowledge graph entities/relationships non-fatally so rate limits don't discard saved analysis
        try:
            kg_service = KnowledgeGraphService(engine)
            await kg_service.extract_for_document(db, doc)
        except Exception as kg_exc:
            logger.warning("Non-fatal knowledge graph enrichment skipped for %s: %s", doc.id, kg_exc)
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return ResearchAnalysisResponse.model_validate(analysis)


@router.get("/{document_id}", response_model=ResearchAnalysisResponse)
def get_analysis(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    analysis = (
        db.query(ResearchAnalysis)
        .filter(ResearchAnalysis.document_id == document_id, ResearchAnalysis.user_id == current_user.id)
        .first()
    )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research analysis has not been generated for this paper yet.",
        )
    return ResearchAnalysisResponse.model_validate(analysis)


@router.post("/{document_id}/regenerate-section", response_model=ResearchAnalysisResponse)
async def regenerate_analysis_section(
    document_id: str,
    payload: RegenerateSectionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _llm_limiter.check(client_key_from_request(request, current_user.id))
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if doc.processing_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document must finish processing before regenerating analysis.",
        )

    extractor = ResearchExtractorService(get_llm_engine())
    try:
        analysis = await extractor.regenerate_section(db, doc, payload.section)
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    return ResearchAnalysisResponse.model_validate(analysis)
