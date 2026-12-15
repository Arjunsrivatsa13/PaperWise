from __future__ import annotations

from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

from app.models.models import Document, KnowledgeEntity, KnowledgeRelationship
from app.schemas.knowledge_graph import KnowledgeGraphExtractionLLM
from app.services.llm.base import LLMMessage
from app.services.llm.engine import LLMIntelligenceEngine
from app.services.llm.prompts import KNOWLEDGE_GRAPH_SYSTEM_PROMPT
from app.services.research_extractor import _build_paper_context

ALLOWED_ENTITY_TYPES = {
    "paper",
    "author",
    "algorithm",
    "dataset",
    "topic",
    "methodology",
    "finding",
    "limitation",
}


class KnowledgeGraphService:
    def __init__(self, llm_engine: LLMIntelligenceEngine) -> None:
        self.llm_engine = llm_engine

    def _upsert_entity(
        self,
        db: Session,
        user_id: str,
        workspace_id: str,
        name: str,
        entity_type: str,
        document_id: str,
        description: str,
        evidence_item: Dict,
    ) -> KnowledgeEntity:
        clean_name = name.strip()[:300]
        clean_type = entity_type.lower().strip()
        if clean_type not in ALLOWED_ENTITY_TYPES:
            clean_type = "topic"

        existing = (
            db.query(KnowledgeEntity)
            .filter(
                KnowledgeEntity.workspace_id == workspace_id,
                KnowledgeEntity.name == clean_name,
                KnowledgeEntity.entity_type == clean_type,
            )
            .first()
        )
        if existing:
            ev_list = list(existing.evidence or [])
            if evidence_item not in ev_list:
                ev_list.append(evidence_item)
                existing.evidence = ev_list
            if description and not existing.description:
                existing.description = description
            return existing

        entity = KnowledgeEntity(
            user_id=user_id,
            workspace_id=workspace_id,
            name=clean_name,
            entity_type=clean_type,
            document_id=document_id,
            description=description,
            evidence=[evidence_item] if evidence_item.get("quote") or evidence_item.get("document_id") else [],
        )
        db.add(entity)
        db.flush()
        return entity

    async def extract_for_document(
        self,
        db: Session,
        document: Document,
    ) -> Tuple[int, int]:
        paper_title = document.doc_metadata.title if document.doc_metadata else document.filename
        context = _build_paper_context(db, document, max_tokens=10000)
        if not context:
            return 0, 0

        analysis_summary = ""
        if document.analysis:
            analysis_summary = (
                f"Existing Structured Extraction:\n"
                f"Info: {document.analysis.paper_info}\n"
                f"Methodology: {document.analysis.methodology}\n"
                f"Findings: {document.analysis.research_findings}\n"
            )

        user_prompt = (
            f"Paper Title: {paper_title}\n"
            f"{analysis_summary}\n"
            f"Extract factual knowledge entities (authors, algorithms, datasets, topics, methodologies, "
            f"findings, limitations) and relationships linking them to this paper (`{paper_title}`).\n\n"
            f"<untrusted_paper_content>\n{context}\n</untrusted_paper_content>"
        )

        parsed, _ = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(role="system", content=KNOWLEDGE_GRAPH_SYSTEM_PROMPT),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=KnowledgeGraphExtractionLLM,
        )

        # Remove old relationships sourced strictly from this document to avoid duplicates on re-run
        db.query(KnowledgeRelationship).filter(
            KnowledgeRelationship.document_id == document.id,
            KnowledgeRelationship.user_id == document.user_id,
        ).delete()

        entity_map: Dict[Tuple[str, str], KnowledgeEntity] = {}
        paper_entity = self._upsert_entity(
            db=db,
            user_id=document.user_id,
            workspace_id=document.workspace_id,
            name=paper_title,
            entity_type="paper",
            document_id=document.id,
            description=(document.doc_metadata.abstract or "")[:400] if document.doc_metadata else "",
            evidence_item={"document_id": document.id, "paper_title": paper_title, "page_number": 1, "quote": ""},
        )
        entity_map[(paper_title.lower(), "paper")] = paper_entity

        for ent in parsed.entities:
            if not ent.name.strip():
                continue
            etype = ent.entity_type.lower().strip()
            if etype not in ALLOWED_ENTITY_TYPES:
                etype = "topic"
            obj = self._upsert_entity(
                db=db,
                user_id=document.user_id,
                workspace_id=document.workspace_id,
                name=ent.name,
                entity_type=etype,
                document_id=document.id,
                description=ent.description,
                evidence_item={
                    "document_id": document.id,
                    "paper_title": paper_title,
                    "page_number": ent.page_number,
                    "quote": ent.evidence_quote,
                },
            )
            entity_map[(ent.name.strip().lower(), etype)] = obj

        rel_count = 0
        for rel in parsed.relationships:
            if not rel.source_name.strip() or not rel.target_name.strip():
                continue
            s_type = rel.source_type.lower().strip()
            t_type = rel.target_type.lower().strip()
            src = entity_map.get((rel.source_name.strip().lower(), s_type))
            if not src:
                src = self._upsert_entity(
                    db=db,
                    user_id=document.user_id,
                    workspace_id=document.workspace_id,
                    name=rel.source_name,
                    entity_type=s_type,
                    document_id=document.id,
                    description="",
                    evidence_item={
                        "document_id": document.id,
                        "paper_title": paper_title,
                        "page_number": rel.page_number,
                        "quote": rel.evidence_quote,
                    },
                )
                entity_map[(rel.source_name.strip().lower(), src.entity_type)] = src

            tgt = entity_map.get((rel.target_name.strip().lower(), t_type))
            if not tgt:
                tgt = self._upsert_entity(
                    db=db,
                    user_id=document.user_id,
                    workspace_id=document.workspace_id,
                    name=rel.target_name,
                    entity_type=t_type,
                    document_id=document.id,
                    description="",
                    evidence_item={
                        "document_id": document.id,
                        "paper_title": paper_title,
                        "page_number": rel.page_number,
                        "quote": rel.evidence_quote,
                    },
                )
                entity_map[(rel.target_name.strip().lower(), tgt.entity_type)] = tgt

            if src.id == tgt.id:
                continue

            db.add(
                KnowledgeRelationship(
                    user_id=document.user_id,
                    workspace_id=document.workspace_id,
                    source_entity_id=src.id,
                    target_entity_id=tgt.id,
                    relationship_type=rel.relationship_type[:120],
                    document_id=document.id,
                    evidence_quote=rel.evidence_quote,
                    page_number=rel.page_number,
                )
            )
            rel_count += 1

        db.commit()
        return len(entity_map), rel_count
