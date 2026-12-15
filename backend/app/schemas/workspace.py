from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    domain: Optional[str] = Field(None, max_length=120)


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    domain: Optional[str] = Field(None, max_length=120)


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    domain: Optional[str]
    created_at: datetime
    updated_at: datetime
    document_count: int = 0

    model_config = {"from_attributes": True}


class WorkspaceOverviewResponse(BaseModel):
    workspace: WorkspaceResponse
    total_papers: int
    processed_papers: int
    processing_papers: int
    failed_papers: int
    analyzed_papers: int
    comparisons_count: int
    gaps_count: int
    reviews_count: int
    conversations_count: int
    research_topics: List[str]
    recent_papers: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]
    research_insights: List[str]
