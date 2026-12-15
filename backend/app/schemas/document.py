from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class DocumentMetadataResponse(BaseModel):
    title: str
    authors: List[str] = []
    publication_year: Optional[int] = None
    abstract: Optional[str] = None
    keywords: List[str] = []
    research_domain: Optional[str] = None
    tables_count: int = 0
    extracted_tables: List[Dict[str, Any]] = []
    headings: List[Dict[str, Any]] = []

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: str
    workspace_id: str
    filename: str
    file_size_bytes: int
    page_count: int
    processing_status: str
    processing_stage: str
    processing_progress: int
    error_message: Optional[str] = None
    ocr_used: int = 0
    upload_date: datetime
    processed_at: Optional[datetime] = None
    doc_metadata: Optional[DocumentMetadataResponse] = None
    has_analysis: bool = False
    chunk_count: int = 0

    model_config = {"from_attributes": True}


class DocumentStatusResponse(BaseModel):
    id: str
    processing_status: str
    processing_stage: str
    processing_progress: int
    error_message: Optional[str] = None
    page_count: int
    ocr_used: int
    processed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DocumentPreviewResponse(BaseModel):
    id: str
    filename: str
    title: str
    page_count: int
    pages: List[Dict[str, Any]]
    tables: List[Dict[str, Any]]
