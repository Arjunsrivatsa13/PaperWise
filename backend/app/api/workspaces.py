from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

import app.config as app_config
from app.core.logging import logger
from app.core.security import get_current_user
from app.database import get_db
from app.services.embeddings import VectorStoreService
from app.models.models import (
    Conversation,
    Document,
    DocumentMetadata,
    LiteratureReview,
    PaperComparison,
    ResearchAnalysis,
    ResearchGap,
    ResearchWorkspace,
    User,
)
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceOverviewResponse,
    WorkspaceResponse,
    WorkspaceUpdate,
)

router = APIRouter(prefix="/api/workspaces", tags=["Workspaces"])


def _get_owned_workspace(db: Session, user_id: str, workspace_id: str) -> ResearchWorkspace:
    ws = (
        db.query(ResearchWorkspace)
        .filter(ResearchWorkspace.id == workspace_id, ResearchWorkspace.user_id == user_id)
        .first()
    )
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    return ws


@router.get("", response_model=List[WorkspaceResponse])
def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspaces = (
        db.query(ResearchWorkspace)
        .filter(ResearchWorkspace.user_id == current_user.id)
        .order_by(ResearchWorkspace.created_at.asc())
        .all()
    )
    counts = dict(
        db.query(Document.workspace_id, func.count(Document.id))
        .filter(Document.user_id == current_user.id)
        .group_by(Document.workspace_id)
        .all()
    )
    results: List[WorkspaceResponse] = []
    for ws in workspaces:
        item = WorkspaceResponse.model_validate(ws)
        item.document_count = int(counts.get(ws.id, 0))
        results.append(item)
    return results


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = ResearchWorkspace(
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        domain=payload.domain.strip() if payload.domain else None,
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    resp = WorkspaceResponse.model_validate(ws)
    resp.document_count = 0
    return resp


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = _get_owned_workspace(db, current_user.id, workspace_id)
    doc_count = (
        db.query(func.count(Document.id))
        .filter(Document.workspace_id == ws.id, Document.user_id == current_user.id)
        .scalar()
        or 0
    )
    resp = WorkspaceResponse.model_validate(ws)
    resp.document_count = int(doc_count)
    return resp


@router.put("/{workspace_id}", response_model=WorkspaceResponse)
def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = _get_owned_workspace(db, current_user.id, workspace_id)
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.description is not None:
        ws.description = payload.description.strip()
    if payload.domain is not None:
        ws.domain = payload.domain.strip()
    db.commit()
    db.refresh(ws)
    doc_count = (
        db.query(func.count(Document.id))
        .filter(Document.workspace_id == ws.id, Document.user_id == current_user.id)
        .scalar()
        or 0
    )
    resp = WorkspaceResponse.model_validate(ws)
    resp.document_count = int(doc_count)
    return resp


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = _get_owned_workspace(db, current_user.id, workspace_id)
    docs = (
        db.query(Document)
        .filter(Document.workspace_id == ws.id, Document.user_id == current_user.id)
        .all()
    )
    vs = VectorStoreService(app_config.get_settings())
    for doc in docs:
        vs.delete_document(doc.id, current_user.id)
        pdf_path = Path(doc.stored_path)
        if pdf_path.exists():
            try:
                pdf_path.unlink()
            except OSError as exc:
                logger.warning("Could not delete file %s during workspace deletion: %s", pdf_path, exc)
    db.delete(ws)
    db.commit()
    return None


@router.get("/{workspace_id}/overview", response_model=WorkspaceOverviewResponse)
def workspace_overview(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = _get_owned_workspace(db, current_user.id, workspace_id)
    docs = (
        db.query(Document)
        .filter(Document.workspace_id == ws.id, Document.user_id == current_user.id)
        .order_by(Document.upload_date.desc())
        .all()
    )

    total = len(docs)
    processed = sum(1 for d in docs if d.processing_status == "completed")
    processing = sum(1 for d in docs if d.processing_status in ("queued", "processing"))
    failed = sum(1 for d in docs if d.processing_status == "failed")

    doc_ids = [d.id for d in docs]
    analyzed = (
        db.query(func.count(ResearchAnalysis.id))
        .filter(ResearchAnalysis.document_id.in_(doc_ids))
        .scalar()
        or 0
        if doc_ids
        else 0
    )

    comparisons = (
        db.query(PaperComparison)
        .filter(PaperComparison.workspace_id == ws.id, PaperComparison.user_id == current_user.id)
        .order_by(PaperComparison.created_at.desc())
        .all()
    )
    gaps = (
        db.query(ResearchGap)
        .filter(ResearchGap.workspace_id == ws.id, ResearchGap.user_id == current_user.id)
        .order_by(ResearchGap.created_at.desc())
        .all()
    )
    reviews = (
        db.query(LiteratureReview)
        .filter(LiteratureReview.workspace_id == ws.id, LiteratureReview.user_id == current_user.id)
        .order_by(LiteratureReview.created_at.desc())
        .all()
    )
    conversations = (
        db.query(Conversation)
        .filter(Conversation.workspace_id == ws.id, Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )

    # Aggregate research topics from document metadata keywords & domains
    topic_counter: Counter[str] = Counter()
    metas = (
        db.query(DocumentMetadata)
        .filter(DocumentMetadata.document_id.in_(doc_ids))
        .all()
        if doc_ids
        else []
    )
    for m in metas:
        if m.research_domain:
            topic_counter[m.research_domain] += 2
        for kw in (m.keywords or []):
            if kw:
                topic_counter[kw] += 1
    research_topics = [t for t, _ in topic_counter.most_common(12)]

    recent_papers = [
        {
            "id": d.id,
            "filename": d.filename,
            "title": d.doc_metadata.title if d.doc_metadata else d.filename,
            "page_count": d.page_count,
            "processing_status": d.processing_status,
            "processing_progress": d.processing_progress,
            "upload_date": d.upload_date.isoformat(),
            "has_analysis": d.analysis is not None,
        }
        for d in docs[:6]
    ]

    activity: List[dict] = []
    for d in docs[:4]:
        activity.append(
            {
                "type": "upload",
                "title": f"Uploaded {d.doc_metadata.title if d.doc_metadata else d.filename}",
                "status": d.processing_status,
                "timestamp": d.upload_date.isoformat(),
            }
        )
    for c in comparisons[:3]:
        activity.append(
            {
                "type": "comparison",
                "title": f"Comparison: {c.title}",
                "status": "completed",
                "timestamp": c.created_at.isoformat(),
            }
        )
    for r in reviews[:3]:
        activity.append(
            {
                "type": "literature_review",
                "title": f"Literature Review: {r.title}",
                "status": "completed",
                "timestamp": r.created_at.isoformat(),
            }
        )
    activity.sort(key=lambda x: x["timestamp"], reverse=True)

    insights: List[str] = []
    if total == 0:
        insights.append("Upload academic PDFs to unlock structured extraction, RAG chat, and gap discovery.")
    else:
        insights.append(f"{processed} of {total} uploaded papers are indexed in the semantic vector store.")
        if processed > analyzed:
            insights.append(
                f"{processed - analyzed} processed paper(s) do not yet have LLM structured research extraction."
            )
        if processed >= 2 and len(comparisons) == 0:
            insights.append("You have multiple processed papers ready for cross-paper comparison and gap discovery.")
        if gaps:
            insights.append(f"{len(gaps)} potential research gap(s) identified across your analyzed collection.")

    ws_resp = WorkspaceResponse.model_validate(ws)
    ws_resp.document_count = total

    return WorkspaceOverviewResponse(
        workspace=ws_resp,
        total_papers=total,
        processed_papers=processed,
        processing_papers=processing,
        failed_papers=failed,
        analyzed_papers=int(analyzed),
        comparisons_count=len(comparisons),
        gaps_count=len(gaps),
        reviews_count=len(reviews),
        conversations_count=len(conversations),
        research_topics=research_topics,
        recent_papers=recent_papers,
        recent_activity=activity[:8],
        research_insights=insights,
    )
