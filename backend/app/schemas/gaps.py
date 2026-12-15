from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class GapDiscoverRequest(BaseModel):
    workspace_id: str
    document_ids: List[str] = Field(..., min_length=1, max_length=15)
    focus_area: Optional[str] = Field(None, max_length=300)


class SupportingPaperRef(BaseModel):
    document_id: str
    paper_title: str


class GapEvidenceItem(BaseModel):
    document_id: str
    paper_title: str
    page_number: Optional[int] = None
    quote: str
    evidence_kind: Literal["explicit_limitation", "observed_omission", "cross_paper_pattern"] = "explicit_limitation"


class ResearchGapItemLLM(BaseModel):
    gap_title: str
    gap_type: Literal["explicit_limitation", "ai_inferred_opportunity"]
    detailed_explanation: str
    supporting_papers: List[SupportingPaperRef] = Field(default_factory=list)
    evidence: List[GapEvidenceItem] = Field(default_factory=list)
    related_limitations: List[str] = Field(default_factory=list)
    why_it_matters: str
    potential_research_questions: List[str] = Field(default_factory=list)
    possible_research_directions: List[str] = Field(default_factory=list)


class ResearchGapBatchLLM(BaseModel):
    collection_scope_note: str = ""
    gaps: List[ResearchGapItemLLM] = Field(default_factory=list)


class ResearchGapResponse(BaseModel):
    id: str
    workspace_id: str
    batch_id: str
    document_ids: List[str]
    gap_title: str
    gap_type: str
    detailed_explanation: str
    supporting_papers: List[SupportingPaperRef]
    evidence: List[GapEvidenceItem]
    related_limitations: List[str]
    why_it_matters: str
    potential_research_questions: List[str]
    possible_research_directions: List[str]
    model_used: str
    created_at: datetime

    model_config = {"from_attributes": True}
