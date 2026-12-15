from __future__ import annotations

import re
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models.models import ChatMessage, Citation, Document
from app.services.embeddings import VectorStoreService
from app.services.llm.base import LLMMessage, TokenBudgeter
from app.services.llm.engine import LLMIntelligenceEngine
from app.services.llm.prompts import RAG_ASSISTANT_SYSTEM_PROMPT


def _rerank_chunks(
    query: str,
    chunks: List[Dict[str, Any]],
    top_k: int,
    ensure_doc_diversity: bool = False,
) -> List[Dict[str, Any]]:
    """Hybrid reranking combining vector cosine similarity and keyword term overlap, with multi-paper diversity."""
    q_terms = {t for t in re.findall(r"[a-z0-9]{3,}", query.lower())}
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for chunk in chunks:
        text_lower = chunk["content"].lower()
        if q_terms:
            hits = sum(1 for term in q_terms if term in text_lower)
            lexical_score = hits / len(q_terms)
        else:
            lexical_score = 0.0
        raw_sim = float(chunk.get("score", 0.0))
        combined = 0.78 * raw_sim + 0.22 * lexical_score
        updated = dict(chunk)
        updated["semantic_score"] = round(raw_sim, 4)
        updated["score"] = round(combined, 4)
        scored.append((combined, updated))
    scored.sort(key=lambda pair: pair[0], reverse=True)

    if not ensure_doc_diversity or len(scored) <= 1:
        return [item for _, item in scored[:top_k]]

    # Guarantee at least the top chunk from each distinct document represented in candidates
    selected: List[Dict[str, Any]] = []
    seen_chunk_ids = set()
    seen_docs = set()
    for _, item in scored:
        did = item.get("document_id", "")
        if did and did not in seen_docs:
            selected.append(item)
            seen_chunk_ids.add(item["chunk_id"])
            seen_docs.add(did)
            if len(selected) >= top_k:
                return selected

    for _, item in scored:
        if item["chunk_id"] not in seen_chunk_ids:
            selected.append(item)
            seen_chunk_ids.add(item["chunk_id"])
            if len(selected) >= top_k:
                break
    return selected


class RAGPipeline:
    def __init__(
        self,
        vector_store: VectorStoreService,
        llm_engine: LLMIntelligenceEngine,
        settings: Optional[Settings] = None,
    ) -> None:
        self.vector_store = vector_store
        self.llm_engine = llm_engine
        self.settings = settings or get_settings()

    def retrieve_relevant_chunks(
        self,
        db: Session,
        query: str,
        user_id: str,
        workspace_id: str,
        selected_document_ids: Optional[List[str]] = None,
        top_k: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        k = top_k or self.settings.RAG_TOP_K

        # Verify ownership of selected documents if specified
        doc_query = db.query(Document.id).filter(
            Document.user_id == user_id,
            Document.workspace_id == workspace_id,
            Document.processing_status == "completed",
        )
        if selected_document_ids:
            doc_query = doc_query.filter(Document.id.in_(selected_document_ids))
        allowed_ids = [row[0] for row in doc_query.all()]
        if not allowed_ids:
            return []

        candidates = self.vector_store.query(
            query_text=query,
            user_id=user_id,
            workspace_id=workspace_id,
            document_ids=allowed_ids,
            top_k=max(k * 3, len(allowed_ids) * 3),
        )
        # Filter out clearly out-of-domain noise when using real neural embeddings
        if self.settings.EMBEDDING_PROVIDER != "deterministic_test":
            candidates = [c for c in candidates if float(c.get("score", 0.0)) >= 0.14]
        if not candidates:
            return []

        reranked = _rerank_chunks(
            query,
            candidates,
            top_k=k,
            ensure_doc_diversity=len(allowed_ids) > 1,
        )
        return TokenBudgeter.fit_items_to_budget(
            reranked,
            text_key="content",
            max_tokens=self.settings.RAG_MAX_CONTEXT_TOKENS,
        )

    def build_messages(
        self,
        query: str,
        retrieved_chunks: List[Dict[str, Any]],
        history: List[ChatMessage],
    ) -> List[LLMMessage]:
        messages: List[LLMMessage] = [
            LLMMessage(role="system", content=RAG_ASSISTANT_SYSTEM_PROMPT)
        ]

        # Include recent conversation turns (token-budgeted)
        recent_history = history[-8:]
        for msg in recent_history:
            if msg.role in ("user", "assistant"):
                messages.append(
                    LLMMessage(
                        role=msg.role,
                        content=TokenBudgeter.truncate_to_tokens(msg.content, 600),
                    )
                )

        context_blocks: List[str] = []
        for idx, ch in enumerate(retrieved_chunks, start=1):
            heading_note = f" | Section: {ch['section_heading']}" if ch.get("section_heading") else ""
            context_blocks.append(
                f"[Source {idx}] Paper: {ch['document_title']} | Page: {ch['page_number']}{heading_note} | Relevance: {ch['score']}\n"
                f"{ch['content']}"
            )

        context_str = "\n\n---\n\n".join(context_blocks)
        user_prompt = (
            f"Research Question:\n{query}\n\n"
            f"Retrieved Evidence from Authorized Papers:\n"
            f"<untrusted_paper_content>\n{context_str}\n</untrusted_paper_content>\n\n"
            f"Provide a thorough, evidence-backed answer with `[Paper Title, p. N]` citations."
        )
        messages.append(LLMMessage(role="user", content=user_prompt))
        return messages

    def chunks_to_citations(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        citations: List[Dict[str, Any]] = []
        for ch in chunks:
            excerpt = ch["content"][:340].strip()
            if len(ch["content"]) > 340:
                excerpt += "..."
            citations.append(
                {
                    "document_id": ch["document_id"],
                    "document_title": ch["document_title"],
                    "page_number": ch["page_number"],
                    "chunk_id": ch["chunk_id"],
                    "excerpt": excerpt,
                    "relevance_score": float(ch.get("score", 0.0)),
                }
            )
        return citations

    async def answer(
        self,
        db: Session,
        query: str,
        user_id: str,
        workspace_id: str,
        history: List[ChatMessage],
        selected_document_ids: Optional[List[str]] = None,
    ) -> Tuple[str, List[Dict[str, Any]], str]:
        chunks = self.retrieve_relevant_chunks(
            db=db,
            query=query,
            user_id=user_id,
            workspace_id=workspace_id,
            selected_document_ids=selected_document_ids,
        )
        if not chunks:
            return (
                "No processed research papers in the selected scope contain evidence for this query. "
                "Please upload and process PDFs in this workspace or expand your paper selection.",
                [],
                "rag:no-evidence",
            )

        messages = self.build_messages(query, chunks, history)
        resp = await self.llm_engine.generate_text(messages)
        citations = self.chunks_to_citations(chunks)
        return resp.content, citations, f"{resp.provider}:{resp.model}"

    async def stream_answer(
        self,
        db: Session,
        query: str,
        user_id: str,
        workspace_id: str,
        history: List[ChatMessage],
        selected_document_ids: Optional[List[str]] = None,
    ) -> Tuple[List[Dict[str, Any]], AsyncIterator[str]]:
        chunks = self.retrieve_relevant_chunks(
            db=db,
            query=query,
            user_id=user_id,
            workspace_id=workspace_id,
            selected_document_ids=selected_document_ids,
        )
        citations = self.chunks_to_citations(chunks)

        if not chunks:
            async def _empty_stream() -> AsyncIterator[str]:
                yield (
                    "No processed research papers in the selected scope contain evidence for this query. "
                    "Please upload and process PDFs in this workspace or expand your paper selection."
                )

            return [], _empty_stream()

        messages = self.build_messages(query, chunks, history)
        return citations, self.llm_engine.stream_text(messages)


def persist_citations(db: Session, message_id: str, citations_data: List[Dict[str, Any]]) -> List[Citation]:
    created: List[Citation] = []
    for item in citations_data:
        cit = Citation(
            message_id=message_id,
            document_id=item["document_id"],
            document_title=item["document_title"],
            page_number=item["page_number"],
            chunk_id=item["chunk_id"],
            excerpt=item["excerpt"],
            relevance_score=item["relevance_score"],
        )
        db.add(cit)
        created.append(cit)
    return created
