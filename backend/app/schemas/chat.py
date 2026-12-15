from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    workspace_id: str
    conversation_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=4000)
    selected_document_ids: List[str] = Field(default_factory=list)
    stream: bool = True
    regenerate_message_id: Optional[str] = None


class CitationResponse(BaseModel):
    id: str
    document_id: str
    document_title: str
    page_number: int
    chunk_id: str
    excerpt: str
    relevance_score: float

    model_config = {"from_attributes": True}


class ChatMessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    model_used: Optional[str] = None
    created_at: datetime
    citations: List[CitationResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ConversationResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    selected_document_ids: List[str]
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}
