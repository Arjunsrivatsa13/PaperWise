from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.models import Document, DocumentChunk, PaperComparison
from app.schemas.comparison import ComparisonDataLLM, NumericMetricSeries
from app.services.llm.base import LLMMessage, TokenBudgeter
from app.services.llm.engine import LLMIntelligenceEngine
from app.services.llm.prompts import COMPARISON_SYSTEM_PROMPT


def gather_multi_paper_context(
    db: Session,
    documents: List[Document],
    max_total_tokens: int = 16000,
) -> str:
    per_doc_budget = max(1200, max_total_tokens // max(1, len(documents)))
    sections: List[str] = []

    for doc in documents:
        title = doc.doc_metadata.title if doc.doc_metadata else doc.filename
        header = f"=== PAPER | document_id: {doc.id} | title: {title} | pages: {doc.page_count} ==="
        parts: List[str] = [header]

        if doc.analysis:
            a = doc.analysis
            parts.append(
                f"Structured Extraction:\n"
                f"- Paper Info: {a.paper_info}\n"
                f"- Objectives: {a.research_objectives}\n"
                f"- Methodology: {a.methodology}\n"
                f"- Findings: {a.research_findings}\n"
                f"- Citations: {a.source_citations[:12]}"
            )

        chunks: List[DocumentChunk] = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index.asc())
            .all()
        )
        used = TokenBudgeter.estimate_tokens("\n".join(parts))
        excerpt_lines: List[str] = []
        for ch in chunks:
            t = TokenBudgeter.estimate_tokens(ch.content)
            if used + t > per_doc_budget:
                break
            excerpt_lines.append(f"[Page {ch.page_number}] {ch.content}")
            used += t
        if excerpt_lines:
            parts.append("Evidence Excerpts:\n" + "\n\n".join(excerpt_lines))

        sections.append("\n".join(parts))

    return "\n\n====================================\n\n".join(sections)


class ComparisonEngineService:
    def __init__(self, llm_engine: LLMIntelligenceEngine) -> None:
        self.llm_engine = llm_engine

    async def create_comparison(
        self,
        db: Session,
        user_id: str,
        workspace_id: str,
        documents: List[Document],
        title: Optional[str] = None,
    ) -> PaperComparison:
        if len(documents) < 2:
            raise ValueError("Select at least 2 processed papers to compare.")

        context = gather_multi_paper_context(db, documents)
        doc_ids = [d.id for d in documents]
        doc_titles: Dict[str, str] = {
            d.id: (d.doc_metadata.title if d.doc_metadata else d.filename) for d in documents
        }

        paper_list_text = "\n".join(f"- {did}: {dtitle}" for did, dtitle in doc_titles.items())
        user_prompt = (
            f"Compare and synthesize the following {len(documents)} research papers:\n"
            f"{paper_list_text}\n\n"
            f"In `comparison_table`, cover dimensions including: Research Objective, Problem Statement, "
            f"Methodology, Algorithms & Models, Datasets, Experimental Setup, Evaluation Metrics, "
            f"Reported Results, Strengths, Limitations, and Future Directions. "
            f"Key `values_by_paper` by paper title.\n\n"
            f"<untrusted_paper_content>\n{context}\n</untrusted_paper_content>"
        )

        parsed, model_used = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(role="system", content=COMPARISON_SYSTEM_PROMPT),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=ComparisonDataLLM,
        )

        # Validate numeric_metrics against actual selected document_ids so nothing bogus slips in
        valid_id_set = set(doc_ids)
        clean_series: List[NumericMetricSeries] = []
        for series in parsed.numeric_metrics:
            valid_points = [pt for pt in series.points if pt.document_id in valid_id_set]
            if len(valid_points) >= 2:
                clean_series.append(
                    NumericMetricSeries(
                        metric_name=series.metric_name,
                        dataset_or_context=series.dataset_or_context,
                        points=valid_points,
                    )
                )
        parsed.numeric_metrics = clean_series

        final_title = title or parsed.title or f"Comparative Synthesis ({len(documents)} Papers)"
        parsed.title = final_title

        record = PaperComparison(
            user_id=user_id,
            workspace_id=workspace_id,
            title=final_title[:500],
            document_ids=doc_ids,
            comparison_data=parsed.model_dump(),
            model_used=model_used,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record


def export_comparison_markdown(comparison: PaperComparison) -> str:
    data = comparison.comparison_data or {}
    lines = [
        f"# {comparison.title}",
        f"*Generated by PAPERWISE ({comparison.model_used})*",
        "",
        "## Overall Comparative Synthesis",
        data.get("overall_comparative_synthesis", ""),
        "",
        "## Side-by-Side Comparison Matrix",
    ]
    for row in data.get("comparison_table", []):
        lines.append(f"### {row.get('dimension', 'Dimension')}")
        for paper_title, val in (row.get("values_by_paper") or {}).items():
            lines.append(f"- **{paper_title}**: {val}")
        if row.get("synthesis_note"):
            lines.append(f"- *Synthesis*: {row['synthesis_note']}")
        lines.append("")

    if data.get("common_methodologies"):
        lines.append("## Common Methodologies")
        lines.extend(f"- {m}" for m in data["common_methodologies"])
        lines.append("")

    if data.get("conflicting_findings"):
        lines.append("## Conflicting Findings")
        for cf in data["conflicting_findings"]:
            lines.append(f"- **{cf.get('topic', '')}**: {cf.get('description', '')} ({cf.get('evidence', '')})")
        lines.append("")

    if data.get("results_comparison"):
        lines.append("## Results Comparison")
        lines.append(data["results_comparison"])
        lines.append("")

    return "\n".join(lines)
