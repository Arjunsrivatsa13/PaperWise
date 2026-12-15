from __future__ import annotations

from typing import Any, Dict, List, Optional, Type

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.models import Document, DocumentChunk, DocumentMetadata, ResearchAnalysis
from app.schemas.research import (
    MethodologySchema,
    PaperInfoSchema,
    ResearchFindingsSchema,
    ResearchObjectivesSchema,
    SourceCitationSchema,
    StructuredPaperAnalysisLLM,
)
from app.services.embeddings import VectorStoreService
from app.services.llm.base import LLMMessage, TokenBudgeter
from app.services.llm.engine import LLMIntelligenceEngine
from app.services.llm.prompts import RESEARCH_EXTRACTION_SYSTEM_PROMPT, SECTION_REGEN_SYSTEM_PROMPT


def _build_paper_context(db: Session, document: Document, max_tokens: int = 14000) -> str:
    chunks: List[DocumentChunk] = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    if not chunks:
        return ""

    # If the paper fits inside budget, include all chunks; otherwise sample start, middle, and end evenly
    total_tokens = sum(c.token_count or TokenBudgeter.estimate_tokens(c.content) for c in chunks)
    selected_chunks: List[DocumentChunk]
    if total_tokens <= max_tokens:
        selected_chunks = chunks
    else:
        n = len(chunks)
        # Always prioritize first 5 chunks (title/abstract/intro) and last 4 chunks (results/limitations/conclusion)
        head = chunks[: min(5, n)]
        tail = chunks[max(5, n - 4) :]
        middle_pool = chunks[min(5, n) : max(5, n - 4)]
        used = sum(TokenBudgeter.estimate_tokens(c.content) for c in head + tail)
        middle_selected: List[DocumentChunk] = []
        if middle_pool and used < max_tokens:
            step = max(1, len(middle_pool) // max(1, (max_tokens - used) // 450))
            for idx in range(0, len(middle_pool), step):
                cand = middle_pool[idx]
                ct = TokenBudgeter.estimate_tokens(cand.content)
                if used + ct > max_tokens:
                    break
                middle_selected.append(cand)
                used += ct
        selected_chunks = head + middle_selected + tail

    blocks = []
    for c in selected_chunks:
        sec = f" | Heading: {c.section_heading}" if c.section_heading else ""
        blocks.append(f"[Page {c.page_number}{sec}]\n{c.content}")
    return "\n\n".join(blocks)


class SectionRegenWrapper(BaseModel):
    section_data: Dict[str, Any]
    source_citations: List[SourceCitationSchema] = []


_SECTION_MODELS: Dict[str, Type[BaseModel]] = {
    "paper_info": PaperInfoSchema,
    "research_objectives": ResearchObjectivesSchema,
    "methodology": MethodologySchema,
    "research_findings": ResearchFindingsSchema,
}


class ResearchExtractorService:
    def __init__(self, llm_engine: LLMIntelligenceEngine) -> None:
        self.llm_engine = llm_engine

    async def analyze_document(
        self,
        db: Session,
        document: Document,
        force_refresh: bool = False,
    ) -> ResearchAnalysis:
        existing: Optional[ResearchAnalysis] = (
            db.query(ResearchAnalysis).filter(ResearchAnalysis.document_id == document.id).first()
        )
        if existing and not force_refresh:
            return existing

        paper_context = _build_paper_context(db, document)
        if not paper_context:
            raise ValueError("Document has no extracted text chunks to analyze.")

        meta_hint = ""
        if document.doc_metadata:
            meta_hint = (
                f"Baseline Extracted Metadata:\n"
                f"Filename: {document.filename}\n"
                f"Preliminary Title: {document.doc_metadata.title}\n"
                f"Pages: {document.page_count}\n"
            )

        user_prompt = (
            f"{meta_hint}\n"
            f"Analyze the following research paper and produce the complete structured extraction.\n"
            f"<untrusted_paper_content>\n{paper_context}\n</untrusted_paper_content>"
        )
        parsed, model_used = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(role="system", content=RESEARCH_EXTRACTION_SYSTEM_PROMPT),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=StructuredPaperAnalysisLLM,
        )

        # Update DocumentMetadata with richer LLM-extracted metadata
        if document.doc_metadata:
            if parsed.paper_info.title:
                document.doc_metadata.title = parsed.paper_info.title[:1000]
                if self.llm_engine.settings.EMBEDDING_PROVIDER != "deterministic_test":
                    VectorStoreService(get_settings()).update_document_title(
                        document.id, document.user_id, parsed.paper_info.title
                    )
            if parsed.paper_info.authors:
                document.doc_metadata.authors = parsed.paper_info.authors
            if parsed.paper_info.publication_year:
                document.doc_metadata.publication_year = parsed.paper_info.publication_year
            if parsed.paper_info.abstract:
                document.doc_metadata.abstract = parsed.paper_info.abstract
            if parsed.paper_info.keywords:
                document.doc_metadata.keywords = parsed.paper_info.keywords
            if parsed.paper_info.research_domain:
                document.doc_metadata.research_domain = parsed.paper_info.research_domain[:255]

        citations_dump = [c.model_dump() for c in parsed.source_citations]

        if existing:
            existing.paper_info = parsed.paper_info.model_dump()
            existing.research_objectives = parsed.research_objectives.model_dump()
            existing.methodology = parsed.methodology.model_dump()
            existing.research_findings = parsed.research_findings.model_dump()
            existing.source_citations = citations_dump
            existing.model_used = model_used
            analysis = existing
        else:
            analysis = ResearchAnalysis(
                document_id=document.id,
                user_id=document.user_id,
                paper_info=parsed.paper_info.model_dump(),
                research_objectives=parsed.research_objectives.model_dump(),
                methodology=parsed.methodology.model_dump(),
                research_findings=parsed.research_findings.model_dump(),
                source_citations=citations_dump,
                model_used=model_used,
            )
            db.add(analysis)

        db.commit()
        db.refresh(analysis)
        return analysis

    async def regenerate_section(
        self,
        db: Session,
        document: Document,
        section_name: str,
    ) -> ResearchAnalysis:
        analysis = db.query(ResearchAnalysis).filter(ResearchAnalysis.document_id == document.id).first()
        if not analysis:
            return await self.analyze_document(db, document, force_refresh=True)

        section_model = _SECTION_MODELS[section_name]
        paper_context = _build_paper_context(db, document)
        section_schema = section_model.model_json_schema()

        user_prompt = (
            f"Regenerate ONLY the `{section_name}` section.\n"
            f"Put the regenerated fields inside `section_data` matching this schema:\n{section_schema}\n\n"
            f"<untrusted_paper_content>\n{paper_context}\n</untrusted_paper_content>"
        )
        parsed, model_used = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(
                    role="system",
                    content=SECTION_REGEN_SYSTEM_PROMPT.replace("{section_name}", section_name),
                ),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=SectionRegenWrapper,
        )

        validated_section = section_model.model_validate(parsed.section_data)
        setattr(analysis, section_name, validated_section.model_dump())

        # Merge citations for this section while keeping other sections' citations
        retained = [c for c in (analysis.source_citations or []) if c.get("section") != section_name]
        new_cits = [
            {**c.model_dump(), "section": section_name} for c in parsed.source_citations
        ]
        analysis.source_citations = retained + new_cits
        analysis.model_used = model_used

        db.commit()
        db.refresh(analysis)
        return analysis
