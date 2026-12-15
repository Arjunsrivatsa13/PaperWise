from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class KnowledgeExtractRequest(BaseModel):
    workspace_id: str
    document_ids: Optional[List[str]] = None


class KnowledgeEntityLLM(BaseModel):
    name: str
    entity_type: str  # paper | author | algorithm | dataset | topic | methodology | finding | limitation
    description: str = ""
    page_number: Optional[int] = None
    evidence_quote: str = ""


class KnowledgeRelationshipLLM(BaseModel):
    source_name: str
    source_type: str
    target_name: str
    target_type: str
    relationship_type: str
    page_number: Optional[int] = None
    evidence_quote: str = ""


class KnowledgeGraphExtractionLLM(BaseModel):
    entities: List[KnowledgeEntityLLM] = Field(default_factory=list)
    relationships: List[KnowledgeRelationshipLLM] = Field(default_factory=list)


class KnowledgeEntityResponse(BaseModel):
    id: str
    name: str
    entity_type: str
    document_id: Optional[str] = None
    description: Optional[str] = None
    evidence: List[Dict[str, Any]] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class KnowledgeRelationshipResponse(BaseModel):
    id: str
    source_entity_id: str
    target_entity_id: str
    relationship_type: str
    document_id: str
    evidence_quote: Optional[str] = None
    page_number: Optional[int] = None

    model_config = {"from_attributes": True}


class KnowledgeGraphResponse(BaseModel):
    workspace_id: str
    entities: List[KnowledgeEntityResponse]
    relationships: List[KnowledgeRelationshipResponse]
