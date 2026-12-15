from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ComparisonCreateRequest(BaseModel):
    workspace_id: str
    document_ids: List[str] = Field(..., min_length=2, max_length=12)
    title: Optional[str] = Field(None, max_length=500)


class ComparisonMatrixRow(BaseModel):
    dimension: str
    values_by_paper: Dict[str, str] = Field(default_factory=dict)
    synthesis_note: str = ""


class SideBySidePaperProfile(BaseModel):
    document_id: str
    paper_title: str
    research_objective: str = ""
    problem_statement: str = ""
    methodology: str = ""
    algorithms_and_models: List[str] = Field(default_factory=list)
    datasets: List[str] = Field(default_factory=list)
    experimental_setup: str = ""
    evaluation_metrics: List[str] = Field(default_factory=list)
    reported_results: str = ""
    strengths: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    future_directions: List[str] = Field(default_factory=list)


class ConflictingFinding(BaseModel):
    topic: str
    description: str
    papers_involved: List[str] = Field(default_factory=list)
    evidence: str = ""


class NumericMetricPoint(BaseModel):
    paper_title: str
    document_id: str
    value: float
    unit: str = ""
    page_number: Optional[int] = None


class NumericMetricSeries(BaseModel):
    metric_name: str
    dataset_or_context: str = ""
    points: List[NumericMetricPoint] = Field(default_factory=list)


class ComparisonDataLLM(BaseModel):
    title: str = ""
    side_by_side_profiles: List[SideBySidePaperProfile] = Field(default_factory=list)
    comparison_table: List[ComparisonMatrixRow] = Field(default_factory=list)
    common_methodologies: List[str] = Field(default_factory=list)
    experimental_differences: List[str] = Field(default_factory=list)
    dataset_comparisons: List[str] = Field(default_factory=list)
    results_comparison: str = ""
    conflicting_findings: List[ConflictingFinding] = Field(default_factory=list)
    advantages_and_disadvantages: List[Dict[str, Any]] = Field(default_factory=list)
    numeric_metrics: List[NumericMetricSeries] = Field(default_factory=list)
    overall_comparative_synthesis: str = ""


class ComparisonResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    document_ids: List[str]
    comparison_data: ComparisonDataLLM
    model_used: str
    created_at: datetime

    model_config = {"from_attributes": True}
