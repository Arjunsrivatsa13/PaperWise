from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.core.security import get_current_user
from app.database import get_db
from app.models.models import (
    Document,
    KnowledgeEntity,
    KnowledgeRelationship,
    ResearchWorkspace,
    User,
)
from app.schemas.knowledge_graph import (
    KnowledgeEntityResponse,
    KnowledgeExtractRequest,
    KnowledgeGraphResponse,
    KnowledgeRelationshipResponse,
)
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.llm.base import LLMConfigurationError, LLMProviderError
from app.services.llm.engine import get_llm_engine

router = APIRouter(prefix="/api/knowledge-graph", tags=["Knowledge Graph"])
_llm_limiter = SlidingWindowRateLimiter(max_requests=get_settings().LLM_RATE_LIMIT_PER_MINUTE, window_seconds=60)


@router.get("", response_model=KnowledgeGraphResponse)
def get_knowledge_graph(
    workspace_id: str = Query(...),
    entity_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = (
        db.query(ResearchWorkspace)
        .filter(ResearchWorkspace.id == workspace_id, ResearchWorkspace.user_id == current_user.id)
        .first()
    )
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    ent_query = db.query(KnowledgeEntity).filter(
        KnowledgeEntity.workspace_id == ws.id,
        KnowledgeEntity.user_id == current_user.id,
    )
    if entity_type:
        ent_query = ent_query.filter(KnowledgeEntity.entity_type == entity_type)
    entities = ent_query.all()
    entity_ids = {e.id for e in entities}

    relationships = (
        db.query(KnowledgeRelationship)
        .filter(
            KnowledgeRelationship.workspace_id == ws.id,
            KnowledgeRelationship.user_id == current_user.id,
        )
        .all()
    )
    if entity_type:
        relationships = [
            r for r in relationships if r.source_entity_id in entity_ids or r.target_entity_id in entity_ids
        ]

    return KnowledgeGraphResponse(
        workspace_id=ws.id,
        entities=[KnowledgeEntityResponse.model_validate(e) for e in entities],
        relationships=[KnowledgeRelationshipResponse.model_validate(r) for r in relationships],
    )


@router.post("/extract")
async def extract_knowledge_graph(
    payload: KnowledgeExtractRequest,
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

    doc_query = db.query(Document).filter(
        Document.workspace_id == ws.id,
        Document.user_id == current_user.id,
        Document.processing_status == "completed",
    )
    if payload.document_ids:
        doc_query = doc_query.filter(Document.id.in_(payload.document_ids))
    docs = doc_query.all()
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No completed documents available in this workspace for knowledge extraction.",
        )

    service = KnowledgeGraphService(get_llm_engine())
    total_entities = 0
    total_rels = 0
    try:
        for doc in docs:
            e_count, r_count = await service.extract_for_document(db, doc)
            total_entities += e_count
            total_rels += r_count
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    return {
        "workspace_id": ws.id,
        "documents_processed": len(docs),
        "entities_extracted": total_entities,
        "relationships_extracted": total_rels,
    }
