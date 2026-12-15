from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.models import Document, ResearchGap
from app.schemas.gaps import ResearchGapBatchLLM
from app.services.comparison_engine import gather_multi_paper_context
from app.services.llm.base import LLMMessage
from app.services.llm.engine import LLMIntelligenceEngine
from app.services.llm.prompts import GAP_DISCOVERY_SYSTEM_PROMPT


class GapDiscoveryService:
    def __init__(self, llm_engine: LLMIntelligenceEngine) -> None:
        self.llm_engine = llm_engine

    async def discover_gaps(
        self,
        db: Session,
        user_id: str,
        workspace_id: str,
        documents: List[Document],
        focus_area: Optional[str] = None,
    ) -> List[ResearchGap]:
        if not documents:
            raise ValueError("Select at least 1 processed paper to discover research gaps.")

        context = gather_multi_paper_context(db, documents)
        doc_ids = [d.id for d in documents]
        focus_instruction = f"Focus Area: {focus_area}\n" if focus_area else ""

        user_prompt = (
            f"{focus_instruction}"
            f"Analyze the following {len(documents)} research papers together and identify 4 to 7 high-value "
            f"potential research gaps within this analyzed collection.\n"
            f"Explicitly separate `explicit_limitation` items (author-reported) from `ai_inferred_opportunity` items.\n"
            f"For every gap include supporting papers, page-numbered evidence quotes, related limitations, "
            f"why it matters, potential research questions, and possible research directions.\n\n"
            f"<untrusted_paper_content>\n{context}\n</untrusted_paper_content>"
        )

        parsed, model_used = await self.llm_engine.generate_structured(
            messages=[
                LLMMessage(role="system", content=GAP_DISCOVERY_SYSTEM_PROMPT),
                LLMMessage(role="user", content=user_prompt),
            ],
            schema=ResearchGapBatchLLM,
        )

        batch_id = str(uuid.uuid4())
        created: List[ResearchGap] = []
        for item in parsed.gaps:
            gap = ResearchGap(
                user_id=user_id,
                workspace_id=workspace_id,
                batch_id=batch_id,
                document_ids=doc_ids,
                gap_title=item.gap_title[:500],
                gap_type=item.gap_type,
                detailed_explanation=item.detailed_explanation,
                supporting_papers=[sp.model_dump() for sp in item.supporting_papers],
                evidence=[ev.model_dump() for ev in item.evidence],
                related_limitations=item.related_limitations,
                why_it_matters=item.why_it_matters,
                potential_research_questions=item.potential_research_questions,
                possible_research_directions=item.possible_research_directions,
                model_used=model_used,
            )
            db.add(gap)
            created.append(gap)

        db.commit()
        for gap in created:
            db.refresh(gap)
        return created
