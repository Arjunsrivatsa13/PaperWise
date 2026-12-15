from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class PaperInfoSchema(BaseModel):
    title: str = ""
    authors: List[str] = Field(default_factory=list)
    publication_year: Optional[int] = None
    abstract: str = ""
    research_domain: str = ""
    keywords: List[str] = Field(default_factory=list)


class ResearchObjectivesSchema(BaseModel):
    research_problem: str = ""
    problem_statement: str = ""
    research_motivation: str = ""
    research_objectives: List[str] = Field(default_factory=list)


class MethodologySchema(BaseModel):
    methodology: str = ""
    algorithms: List[str] = Field(default_factory=list)
    models: List[str] = Field(default_factory=list)
    datasets: List[str] = Field(default_factory=list)
    experimental_setup: str = ""
    evaluation_metrics: List[str] = Field(default_factory=list)


class ResearchFindingsSchema(BaseModel):
    main_findings: List[str] = Field(default_factory=list)
    experimental_results: str = ""
    important_observations: List[str] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    future_scope: List[str] = Field(default_factory=list)


class SourceCitationSchema(BaseModel):
    section: str
    claim: str
    page_number: Optional[int] = None
    quote: str = ""


class StructuredPaperAnalysisLLM(BaseModel):
    paper_info: PaperInfoSchema
    research_objectives: ResearchObjectivesSchema
    methodology: MethodologySchema
    research_findings: ResearchFindingsSchema
    source_citations: List[SourceCitationSchema] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    document_id: str
    force_refresh: bool = False


class RegenerateSectionRequest(BaseModel):
    section: Literal["paper_info", "research_objectives", "methodology", "research_findings"]


class ResearchAnalysisResponse(BaseModel):
    id: str
    document_id: str
    paper_info: PaperInfoSchema
    research_objectives: ResearchObjectivesSchema
    methodology: MethodologySchema
    research_findings: ResearchFindingsSchema
    source_citations: List[SourceCitationSchema]
    model_used: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
