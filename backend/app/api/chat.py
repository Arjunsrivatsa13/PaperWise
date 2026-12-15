from __future__ import annotations

import json
from typing import AsyncIterator, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.core.security import get_current_user
from app.database import SessionLocal, get_db
from app.models.models import ChatMessage, Conversation, ResearchWorkspace, User
from app.schemas.chat import ChatMessageResponse, ChatRequest, CitationResponse, ConversationResponse
from app.services.embeddings import VectorStoreService
from app.services.llm.base import LLMConfigurationError, LLMProviderError
from app.services.llm.engine import get_llm_engine
from app.services.rag_pipeline import RAGPipeline, persist_citations

router = APIRouter(prefix="/api/chat", tags=["AI Research Assistant"])
_llm_limiter = SlidingWindowRateLimiter(max_requests=get_settings().LLM_RATE_LIMIT_PER_MINUTE, window_seconds=60)


def _get_rag_pipeline() -> RAGPipeline:
    settings = get_settings()
    return RAGPipeline(
        vector_store=VectorStoreService(settings),
        llm_engine=get_llm_engine(),
        settings=settings,
    )


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("")
async def chat_with_research(
    payload: ChatRequest,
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

    if payload.conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == payload.conversation_id, Conversation.user_id == current_user.id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        conv.selected_document_ids = payload.selected_document_ids
    else:
        conv = Conversation(
            user_id=current_user.id,
            workspace_id=ws.id,
            title=payload.message.strip()[:80],
            selected_document_ids=payload.selected_document_ids,
        )
        db.add(conv)
        db.flush()

    history = list(conv.messages or [])

    if payload.regenerate_message_id:
        # Remove the assistant message being regenerated if it belongs to this conversation
        target = (
            db.query(ChatMessage)
            .filter(
                ChatMessage.id == payload.regenerate_message_id,
                ChatMessage.conversation_id == conv.id,
                ChatMessage.role == "assistant",
            )
            .first()
        )
        if target:
            history = [m for m in history if m.created_at < target.created_at]
            db.delete(target)
            db.flush()
    else:
        user_msg = ChatMessage(
            conversation_id=conv.id,
            role="user",
            content=payload.message.strip(),
        )
        db.add(user_msg)
        db.flush()

    db.commit()
    db.refresh(conv)
    conv_id = conv.id
    user_id = current_user.id
    ws_id = ws.id
    selected_ids = list(payload.selected_document_ids)
    query_text = payload.message.strip()

    rag = _get_rag_pipeline()

    if not payload.stream:
        try:
            answer_text, citations_data, model_used = await rag.answer(
                db=db,
                query=query_text,
                user_id=user_id,
                workspace_id=ws_id,
                history=history,
                selected_document_ids=selected_ids,
            )
        except LLMConfigurationError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
        except LLMProviderError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

        assistant_msg = ChatMessage(
            conversation_id=conv_id,
            role="assistant",
            content=answer_text,
            model_used=model_used,
        )
        db.add(assistant_msg)
        db.flush()
        persist_citations(db, assistant_msg.id, citations_data)
        db.commit()
        db.refresh(assistant_msg)
        return {
            "conversation_id": conv_id,
            "message": ChatMessageResponse.model_validate(assistant_msg),
        }

    # Streaming SSE response: validate LLM provider credentials eagerly before committing/streaming
    try:
        citations_data, token_stream = await rag.stream_answer(
            db=db,
            query=query_text,
            user_id=user_id,
            workspace_id=ws_id,
            history=history,
            selected_document_ids=selected_ids,
        )
        if citations_data:
            rag.llm_engine._get_provider()
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))

    settings = get_settings()
    model_label = f"{settings.LLM_PROVIDER}:{settings.LLM_MODEL}" if citations_data else "rag:no-evidence"

    async def event_generator() -> AsyncIterator[str]:
        yield _format_sse("meta", {"conversation_id": conv_id, "citations": citations_data})
        accumulated: List[str] = []
        try:
            async for delta in token_stream:
                accumulated.append(delta)
                yield _format_sse("delta", {"text": delta})
        except (LLMConfigurationError, LLMProviderError, Exception) as exc:
            yield _format_sse("error", {"detail": str(exc)})
            return

        full_text = "".join(accumulated).strip()
        if not full_text:
            full_text = "No response was generated by the model."

        save_db = SessionLocal()
        try:
            assistant_msg = ChatMessage(
                conversation_id=conv_id,
                role="assistant",
                content=full_text,
                model_used=model_label,
            )
            save_db.add(assistant_msg)
            save_db.flush()
            cits = persist_citations(save_db, assistant_msg.id, citations_data)
            save_db.commit()
            save_db.refresh(assistant_msg)
            yield _format_sse(
                "done",
                {
                    "conversation_id": conv_id,
                    "message": {
                        "id": assistant_msg.id,
                        "conversation_id": conv_id,
                        "role": "assistant",
                        "content": assistant_msg.content,
                        "model_used": assistant_msg.model_used,
                        "created_at": assistant_msg.created_at.isoformat(),
                        "citations": [
                            CitationResponse.model_validate(c).model_dump() for c in cits
                        ],
                    },
                },
            )
        finally:
            save_db.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/history", response_model=List[ConversationResponse])
def get_chat_history(
    workspace_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Conversation).filter(Conversation.user_id == current_user.id)
    if workspace_id:
        query = query.filter(Conversation.workspace_id == workspace_id)
    convs = query.order_by(Conversation.updated_at.desc()).all()
    return [ConversationResponse.model_validate(c) for c in convs]


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return ConversationResponse.model_validate(conv)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return None
