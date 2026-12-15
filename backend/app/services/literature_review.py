from __future__ import annotations

import html
import io
from typing import Dict, List, Optional

import fitz
from docx import Document as DocxDocument
from docx.shared import Pt, RGBColor
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.models import Document, LiteratureReview
from app.schemas.literature import (
    LITERATURE_SECTION_KEYS,
    LiteratureSectionsLLM,
)
from app.services.comparison_engine import gather_multi_paper_context
from app.services.llm.base import LLMMessage
from app.services.llm.engine import LLMIntelligenceEngine
from app.services.llm.prompts import (
    LITERATURE_REVIEW_SYSTEM_PROMPT,
    LITERATURE_SECTION_REGEN_PROMPT,
)

SECTION_LABELS: Dict[str, str] = {
    "introduction": "1. Introduction",
    "research_background": "2. Research Background",
    "related_studies": "3. Related Studies",
    "methodological_analysis": "4. Methodological Analysis",
    "comparative_synthesis": "5. Comparative Synthesis",
    "common_findings": "6. Common Findings",
    "conflicting_findings": "7. Conflicting Findings",
    "research_limitations": "8. Research Limitations",
    "research_gaps": "9. Research Gaps",
    "future_directions": "10. Future Directions",
    "conclusion": "11. Conclusion",
}


class _SingleSectionRegenLLM(BaseModel):
    section_content: str


class LiteratureReviewService:
    def __init__(self, llm_engine: LLMIntelligenceEngine) -> None:
        self.llm_engine = llm_engine

    async def generate_review(
        self,
        db: Session,
        user_id: str,
        workspace_id: str,
        documents: List[Document],
        topic: str,
        scope: str,
        organization_style: str = "thematic",
    ) -> LiteratureReview:
        if not documents:
            raise ValueError("Select at least 1 processed paper to generate a literature review.")

        context = gather_multi_paper_context(db, documents, max_total_tokens=16000)
        doc_ids = [d.id for d in documents]
        allowed_id_set = set(doc_ids)

        paper_catalog = "\n".join(
            f"- document_id: {d.id} | title: {d.doc_metadata.title if d.doc_metadata else d.filename} | year: {d.doc_metadata.publication_year if d.doc_metadata else 'unknown'} | pages: {d.page_count}"
            for d in documents
        )
        org_instruction = (
            "Organize Related Studies and Comparative Synthesis CHRONOLOGICALLY by publication year, tracing how ideas evolved over time."
            if organization_style == "chronological"
            else "Organize Related Studies and Comparative Synthesis THEMATICALLY around shared concepts, methodologies, and research threads."
        )

        user_prompt = (
            f"Topic: {topic}\n"
            f"Review Scope: {scope}\n"
            f"Organization Style: {organization_style.upper()} — {org_instruction}\n\n"
            f"Authorized Source Papers (cite ONLY these):\n{paper_catalog}\n\n"
            f"Generate all 11 academic sections synthesizing these papers with inline `[Paper Title, p. N]` citations.\n"
            f"<untrusted_paper_content>\n{context}\n</untrusted_paper_content>"
        )

        parsed, model_used = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(role="system", content=LITERATURE_REVIEW_SYSTEM_PROMPT),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=LiteratureSectionsLLM,
            max_tokens=6000,
        )

        sections = {k: getattr(parsed, k, "") for k in LITERATURE_SECTION_KEYS}
        valid_citations = [
            c.model_dump() for c in parsed.citations_used if c.document_id in allowed_id_set
        ]

        review = LiteratureReview(
            user_id=user_id,
            workspace_id=workspace_id,
            title=parsed.title[:500] or f"Literature Review: {topic}",
            topic=topic[:500],
            scope=scope,
            document_ids=doc_ids,
            sections=sections,
            citations_used=valid_citations,
            unsupported_claims=parsed.unsupported_claims,
            model_used=model_used,
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        return review

    async def regenerate_section(
        self,
        db: Session,
        review: LiteratureReview,
        documents: List[Document],
        section_key: str,
        instructions: Optional[str] = None,
    ) -> LiteratureReview:
        context = gather_multi_paper_context(db, documents, max_total_tokens=14000)
        current_text = (review.sections or {}).get(section_key, "")
        extra = f"\nUser refinement instructions: {instructions}" if instructions else ""

        user_prompt = (
            f"Literature Review Topic: {review.topic}\n"
            f"Scope: {review.scope}\n"
            f"Target Section: {SECTION_LABELS.get(section_key, section_key)}\n"
            f"Current Section Draft:\n{current_text}{extra}\n\n"
            f"<untrusted_paper_content>\n{context}\n</untrusted_paper_content>"
        )

        parsed, model_used = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(
                    role="system",
                    content=LITERATURE_SECTION_REGEN_PROMPT.replace("{section_name}", section_key),
                ),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=_SingleSectionRegenLLM,
        )

        updated_sections = dict(review.sections or {})
        updated_sections[section_key] = parsed.section_content
        review.sections = updated_sections
        review.model_used = model_used
        db.commit()
        db.refresh(review)
        return review


def export_literature_docx(review: LiteratureReview) -> bytes:
    doc = DocxDocument()

    title_p = doc.add_heading(review.title, level=0)
    for run in title_p.runs:
        run.font.color.rgb = RGBColor(0x70, 0x47, 0xD7)

    meta = doc.add_paragraph()
    meta_run = meta.add_run(
        f"Topic: {review.topic}\nScope: {review.scope}\nGenerated by PAPERWISE ({review.model_used})"
    )
    meta_run.font.size = Pt(10)
    meta_run.font.color.rgb = RGBColor(0x81, 0x7B, 0x91)

    sections = review.sections or {}
    for key in LITERATURE_SECTION_KEYS:
        heading_label = SECTION_LABELS.get(key, key.replace("_", " ").title())
        h = doc.add_heading(heading_label, level=1)
        for run in h.runs:
            run.font.color.rgb = RGBColor(0x28, 0x24, 0x3A)
        content = sections.get(key, "").strip()
        for para in content.split("\n\n"):
            if para.strip():
                doc.add_paragraph(para.strip())

    if review.citations_used:
        doc.add_heading("Source References", level=1)
        for cit in review.citations_used:
            pages = ", ".join(str(p) for p in cit.get("pages_referenced", []))
            page_note = f" (pp. {pages})" if pages else ""
            doc.add_paragraph(f"• {cit.get('paper_title', 'Paper')}{page_note}")

    if review.unsupported_claims:
        doc.add_heading("Evidence Boundary Notes (Unsupported / Unverified Claims)", level=1)
        for claim in review.unsupported_claims:
            doc.add_paragraph(f"• {claim}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_literature_pdf(review: LiteratureReview) -> bytes:
    """Render a clean, multi-page academic PDF using PyMuPDF Story."""
    sections = review.sections or {}
    parts: List[str] = [
        f"<h1>{html.escape(review.title)}</h1>",
        f"<p class='meta'><strong>Topic:</strong> {html.escape(review.topic)}<br/>"
        f"<strong>Scope:</strong> {html.escape(review.scope)}<br/>"
        f"<strong>Engine:</strong> PAPERWISE ({html.escape(review.model_used)})</p>",
    ]

    for key in LITERATURE_SECTION_KEYS:
        heading_label = SECTION_LABELS.get(key, key.replace("_", " ").title())
        parts.append(f"<h2>{html.escape(heading_label)}</h2>")
        content = sections.get(key, "").strip()
        for para in content.split("\n\n"):
            if para.strip():
                safe_para = html.escape(para.strip()).replace("\n", "<br/>")
                parts.append(f"<p>{safe_para}</p>")

    if review.citations_used:
        parts.append("<h2>Source References</h2><ul>")
        for cit in review.citations_used:
            pages = ", ".join(str(p) for p in cit.get("pages_referenced", []))
            page_note = f" (pp. {pages})" if pages else ""
            parts.append(f"<li>{html.escape(str(cit.get('paper_title', 'Paper')))}{html.escape(page_note)}</li>")
        parts.append("</ul>")

    if review.unsupported_claims:
        parts.append("<h2>Evidence Boundary Notes</h2><ul>")
        for claim in review.unsupported_claims:
            parts.append(f"<li>{html.escape(str(claim))}</li>")
        parts.append("</ul>")

    html_doc = f"""
    <html>
      <head>
        <style>
          body {{ font-family: sans-serif; font-size: 10.5pt; line-height: 1.5; color: #28243A; }}
          h1 {{ color: #7047D7; font-size: 18pt; margin-bottom: 6pt; }}
          h2 {{ color: #28243A; font-size: 13pt; margin-top: 14pt; margin-bottom: 4pt; border-bottom: 1px solid #E9E2F3; padding-bottom: 2pt; }}
          p {{ margin-top: 0; margin-bottom: 8pt; }}
          .meta {{ color: #817B91; font-size: 9pt; margin-bottom: 14pt; }}
          ul {{ margin-top: 4pt; margin-bottom: 10pt; padding-left: 16pt; }}
          li {{ margin-bottom: 4pt; }}
        </style>
      </head>
      <body>{''.join(parts)}</body>
    </html>
    """

    buf = io.BytesIO()
    story = fitz.Story(html=html_doc)
    mediabox = fitz.paper_rect("letter")
    where = mediabox + (54, 54, -54, -54)  # 0.75-inch margins
    writer = fitz.DocumentWriter(buf)
    more = 1
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device, None)
        writer.end_page()
    writer.close()
    return buf.getvalue()
