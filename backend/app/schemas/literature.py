from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


LITERATURE_SECTION_KEYS = [
    "introduction",
    "research_background",
    "related_studies",
    "methodological_analysis",
    "comparative_synthesis",
    "common_findings",
    "conflicting_findings",
    "research_limitations",
    "research_gaps",
    "future_directions",
    "conclusion",
]

LiteratureSectionKey = Literal[
    "introduction",
    "research_background",
    "related_studies",
    "methodological_analysis",
    "comparative_synthesis",
    "common_findings",
    "conflicting_findings",
    "research_limitations",
    "research_gaps",
    "future_directions",
    "conclusion",
]


class LiteratureCitationUsed(BaseModel):
    document_id: str
    paper_title: str
    pages_referenced: List[int] = Field(default_factory=list)
    citation_label: str = ""


class LiteratureSectionsLLM(BaseModel):
    title: str
    introduction: str
    research_background: str
    related_studies: str
    methodological_analysis: str
    comparative_synthesis: str
    common_findings: str
    conflicting_findings: str
    research_limitations: str
    research_gaps: str
    future_directions: str
    conclusion: str
    citations_used: List[LiteratureCitationUsed] = Field(default_factory=list)
    unsupported_claims: List[str] = Field(default_factory=list)


class LiteratureGenerateRequest(BaseModel):
    workspace_id: str
    document_ids: List[str] = Field(..., min_length=1, max_length=15)
    topic: str = Field(..., min_length=3, max_length=500)
    scope: str = Field(..., min_length=5, max_length=2000)
    organization_style: Literal["thematic", "chronological"] = "thematic"


class LiteratureUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=500)
    sections: Dict[str, str]


class LiteratureSectionRegenerateRequest(BaseModel):
    section: LiteratureSectionKey
    instructions: Optional[str] = Field(None, max_length=500)


class LiteratureReviewResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    topic: str
    scope: str
    document_ids: List[str]
    sections: Dict[str, str]
    citations_used: List[LiteratureCitationUsed]
    unsupported_claims: List[str]
    model_used: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
