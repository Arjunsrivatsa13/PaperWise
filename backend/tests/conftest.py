from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import AsyncIterator, List

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import Base, get_db
from app.main import app
from app.services.embeddings import DeterministicTestEmbedder, VectorStoreService
from app.services.llm.base import BaseLLMProvider, LLMMessage, LLMResponse
from app.services.llm.engine import LLMIntelligenceEngine


def create_sample_academic_pdf(
    path: Path,
    title: str,
    authors: str,
    year: int,
    abstract: str,
    methodology_text: str,
    results_text: str,
    limitations_text: str,
    table_rows: List[List[str]] = None,
) -> Path:
    doc = fitz.open()
    doc.set_metadata({"title": title, "author": authors, "creationDate": f"D:{year}0501000000"})

    # Page 1: Title, Authors, Abstract, Introduction
    p1 = doc.new_page()
    p1.insert_text((50, 60), title, fontsize=16)
    p1.insert_text((50, 90), f"Authors: {authors} ({year})", fontsize=11)
    p1.insert_text((50, 125), "Abstract", fontsize=13)
    p1.insert_textbox(fitz.Rect(50, 140, 540, 290), abstract, fontsize=10.5)
    p1.insert_text((50, 310), "1. Introduction", fontsize=13)
    p1.insert_textbox(
        fitz.Rect(50, 328, 540, 520),
        f"This study investigates {title}. Modern scientific retrieval requires structured synthesis "
        f"across heterogeneous corpora while grounding every claim in verifiable page-level citations.",
        fontsize=10.5,
    )
    p1.insert_text((50, 540), f"Keywords: neural retrieval, transformer, benchmarking, {year}", fontsize=10)

    # Page 2: Methodology & Table
    p2 = doc.new_page()
    p2.insert_text((50, 60), "2. Methodology and Experimental Setup", fontsize=13)
    p2.insert_textbox(fitz.Rect(50, 80, 540, 260), methodology_text, fontsize=10.5)

    if table_rows:
        # Draw a crisp grid table so pdfplumber extracts it cleanly
        start_x, start_y = 50, 290
        col_w = 150
        row_h = 26
        for r_idx, row in enumerate(table_rows):
            for c_idx, cell in enumerate(row):
                rect = fitz.Rect(
                    start_x + c_idx * col_w,
                    start_y + r_idx * row_h,
                    start_x + (c_idx + 1) * col_w,
                    start_y + (r_idx + 1) * row_h,
                )
                p2.draw_rect(rect, color=(0, 0, 0), width=0.8)
                p2.insert_text((rect.x0 + 6, rect.y0 + 17), str(cell), fontsize=10)

    # Page 3: Results, Limitations, Future Work
    p3 = doc.new_page()
    p3.insert_text((50, 60), "3. Experimental Results", fontsize=13)
    p3.insert_textbox(fitz.Rect(50, 80, 540, 260), results_text, fontsize=10.5)
    p3.insert_text((50, 290), "4. Limitations and Future Scope", fontsize=13)
    p3.insert_textbox(fitz.Rect(50, 310, 540, 520), limitations_text, fontsize=10.5)

    doc.save(str(path))
    doc.close()
    return path


def create_scanned_image_pdf(path: Path) -> Path:
    """Create a PDF whose page contains only a raster image (no selectable text)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (600, 300), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((30, 50), "SCANNED RESEARCH PAPER PAGE", fill=(0, 0, 0))
    img_bytes_path = path.with_suffix(".png")
    img.save(img_bytes_path)

    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(40, 40, 520, 280), filename=str(img_bytes_path))
    doc.save(str(path))
    doc.close()
    img_bytes_path.unlink(missing_ok=True)
    return path


class ScriptedTestLLMProvider(BaseLLMProvider):
    """Test-only LLM provider returning valid schema-compliant responses for deterministic tests."""

    provider_name = "test-llm"

    def __init__(self) -> None:
        self.calls: List[str] = []

    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        timeout_seconds: int = 90,
    ) -> LLMResponse:
        sys_txt = messages[0].content if messages else ""
        usr_txt = messages[-1].content if messages else ""
        self.calls.append(usr_txt[:120])

        if "SectionRegenWrapper" in usr_txt or "Regenerate ONLY the `" in usr_txt:
            if "methodology" in usr_txt:
                payload = {
                    "section_data": {
                        "methodology": "Regenerated hybrid sparse-dense retrieval pipeline.",
                        "algorithms": ["BM25", "Bi-Encoder Cosine"],
                        "models": ["SciBERT"],
                        "datasets": ["SciFact"],
                        "experimental_setup": "5-fold cross validation on NVIDIA A100.",
                        "evaluation_metrics": ["F1", "MRR@10"],
                    },
                    "source_citations": [
                        {"section": "methodology", "claim": "Hybrid sparse-dense pipeline", "page_number": 2, "quote": "Bi-Encoder Cosine"}
                    ],
                }
            else:
                payload = {
                    "section_data": {
                        "title": "Regenerated Title",
                        "authors": ["Alice Smith"],
                        "publication_year": 2025,
                        "abstract": "Regenerated abstract summary.",
                        "research_domain": "NLP",
                        "keywords": ["retrieval"],
                    },
                    "source_citations": [],
                }
            return LLMResponse(content=json.dumps(payload), model=model, provider=self.provider_name)

        if "StructuredPaperAnalysisLLM" in usr_txt or "paper_info" in usr_txt and "research_objectives" in usr_txt:
            payload = {
                "paper_info": {
                    "title": "Graph-Enhanced Academic Retrieval",
                    "authors": ["Alice Smith", "Bob Lee"],
                    "publication_year": 2025,
                    "abstract": "We propose graph-enhanced retrieval over scholarly corpora.",
                    "research_domain": "Information Retrieval",
                    "keywords": ["RAG", "Knowledge Graph", "SciFact"],
                },
                "research_objectives": {
                    "research_problem": "Multi-hop evidence synthesis across scientific articles.",
                    "problem_statement": "Flat chunk retrieval misses cross-section citations.",
                    "research_motivation": "Reduce hallucination in academic QA.",
                    "research_objectives": ["Improve multi-hop recall", "Preserve page citations"],
                },
                "methodology": {
                    "methodology": "Combines dense embeddings with citation graph expansion.",
                    "algorithms": ["Hybrid RAG", "PageRank Expansion"],
                    "models": ["MiniLM-L6", "Gemini-2.5-Flash"],
                    "datasets": ["SciFact", "QASPER"],
                    "experimental_setup": "Evaluated on 500 scientific QA pairs with top-8 retrieval.",
                    "evaluation_metrics": ["F1", "Exact Match"],
                },
                "research_findings": {
                    "main_findings": ["Achieves 88.4% F1 on SciFact multi-hop benchmark."],
                    "experimental_results": "88.4% F1 vs 79.1% BM25 baseline (Page 3).",
                    "important_observations": ["Table parsing improved numeric QA accuracy by 11%."],
                    "strengths": ["Page-level citation grounding"],
                    "limitations": ["Evaluated primarily on English computer science papers."],
                    "future_scope": ["Cross-lingual scientific synthesis"],
                },
                "source_citations": [
                    {
                        "section": "research_findings",
                        "claim": "Achieves 88.4% F1 on SciFact",
                        "page_number": 3,
                        "quote": "88.4% F1",
                    }
                ],
            }
            return LLMResponse(content=json.dumps(payload), model=model, provider=self.provider_name)

        if "ComparisonDataLLM" in usr_txt or "side_by_side_profiles" in usr_txt:
            # Extract document IDs from prompt
            import re
            doc_ids = re.findall(r"document_id:\s*([a-f0-9-]+)", usr_txt)
            p1_id = doc_ids[0] if len(doc_ids) > 0 else "doc-1"
            p2_id = doc_ids[1] if len(doc_ids) > 1 else "doc-2"
            payload = {
                "title": "Comparative Synthesis of Retrieval Architectures",
                "side_by_side_profiles": [
                    {
                        "document_id": p1_id,
                        "paper_title": "Paper A",
                        "research_objective": "Graph RAG",
                        "problem_statement": "Multi-hop gaps",
                        "methodology": "Dense + Graph",
                        "algorithms_and_models": ["SciBERT"],
                        "datasets": ["SciFact"],
                        "experimental_setup": "Top-8 retrieval",
                        "evaluation_metrics": ["F1"],
                        "reported_results": "88.4% F1",
                        "strengths": ["High recall"],
                        "limitations": ["English only"],
                        "future_directions": ["Multilingual"],
                    },
                    {
                        "document_id": p2_id,
                        "paper_title": "Paper B",
                        "research_objective": "Sparse Reranking",
                        "problem_statement": "Latency in dense search",
                        "methodology": "BM25 + CrossEncoder",
                        "algorithms_and_models": ["DeBERTa"],
                        "datasets": ["SciFact"],
                        "experimental_setup": "Top-10 rerank",
                        "evaluation_metrics": ["F1"],
                        "reported_results": "84.2% F1",
                        "strengths": ["Low latency"],
                        "limitations": ["Small context window"],
                        "future_directions": ["Long-context reranking"],
                    },
                ],
                "comparison_table": [
                    {
                        "dimension": "Methodology",
                        "values_by_paper": {"Paper A": "Dense + Graph", "Paper B": "BM25 + CrossEncoder"},
                        "synthesis_note": "Paper A prioritizes recall; Paper B prioritizes speed.",
                    }
                ],
                "common_methodologies": ["Two-stage retrieval and reranking"],
                "experimental_differences": ["Graph expansion vs cross-encoder reranking"],
                "dataset_comparisons": ["Both evaluate on SciFact."],
                "results_comparison": "Paper A reaches 88.4% F1 while Paper B achieves 84.2% F1 on SciFact [Paper A, p. 3].",
                "conflicting_findings": [
                    {
                        "topic": "Chunk Size",
                        "description": "Paper A favors 450-token chunks while Paper B favors 200-token chunks.",
                        "papers_involved": ["Paper A", "Paper B"],
                        "evidence": "Reported in methodology sections (p. 2).",
                    }
                ],
                "advantages_and_disadvantages": [
                    {"paper": "Paper A", "advantages": ["Higher accuracy"], "disadvantages": ["Higher index time"]}
                ],
                "numeric_metrics": [
                    {
                        "metric_name": "F1 Score (%)",
                        "dataset_or_context": "SciFact",
                        "points": [
                            {"paper_title": "Paper A", "document_id": p1_id, "value": 88.4, "unit": "%", "page_number": 3},
                            {"paper_title": "Paper B", "document_id": p2_id, "value": 84.2, "unit": "%", "page_number": 3},
                        ],
                    }
                ],
                "overall_comparative_synthesis": "Graph-augmented retrieval outperforms sparse-only reranking on multi-hop tasks.",
            }
            return LLMResponse(content=json.dumps(payload), model=model, provider=self.provider_name)

        if "ResearchGapBatchLLM" in usr_txt or "gap_type" in usr_txt:
            import re
            doc_ids = re.findall(r"document_id:\s*([a-f0-9-]+)", usr_txt)
            p1_id = doc_ids[0] if doc_ids else "doc-1"
            payload = {
                "collection_scope_note": "Gaps identified strictly within the analyzed paper collection.",
                "gaps": [
                    {
                        "gap_title": "Lack of Cross-Lingual Biomedical Evaluation",
                        "gap_type": "explicit_limitation",
                        "detailed_explanation": "Both analyzed papers restrict benchmarks to English corpora.",
                        "supporting_papers": [{"document_id": p1_id, "paper_title": "Paper A"}],
                        "evidence": [
                            {
                                "document_id": p1_id,
                                "paper_title": "Paper A",
                                "page_number": 3,
                                "quote": "Evaluated primarily on English computer science papers.",
                                "evidence_kind": "explicit_limitation",
                            }
                        ],
                        "related_limitations": ["Monolingual training data"],
                        "why_it_matters": "Non-English clinical and regional studies remain underserved.",
                        "potential_research_questions": ["How does multilingual dense retrieval perform on non-English abstracts?"],
                        "possible_research_directions": ["Benchmark multilingual encoders on translated SciFact splits."],
                    },
                    {
                        "gap_title": "Untested Hybrid Graph + Cross-Encoder Latency Trade-off",
                        "gap_type": "ai_inferred_opportunity",
                        "detailed_explanation": "Paper A uses graph expansion and Paper B uses cross-encoders, but neither evaluates their combination.",
                        "supporting_papers": [{"document_id": p1_id, "paper_title": "Paper A"}],
                        "evidence": [
                            {
                                "document_id": p1_id,
                                "paper_title": "Paper A",
                                "page_number": 2,
                                "quote": "Combines dense embeddings with citation graph expansion.",
                                "evidence_kind": "cross_paper_pattern",
                            }
                        ],
                        "related_limitations": ["Latency overhead"],
                        "why_it_matters": "Combining both could balance multi-hop recall with precision.",
                        "potential_research_questions": ["Does pruned graph expansion + lightweight reranking beat both baselines?"],
                        "possible_research_directions": ["Evaluate latency-accuracy Pareto frontier."],
                    },
                ],
            }
            return LLMResponse(content=json.dumps(payload), model=model, provider=self.provider_name)

        if "LiteratureSectionsLLM" in usr_txt:
            import re
            doc_ids = re.findall(r"document_id:\s*([a-f0-9-]+)", usr_txt)
            p1_id = doc_ids[0] if doc_ids else "doc-1"
            payload = {
                "title": "Advances in Evidence-Grounded Scientific Retrieval: A Literature Review",
                "introduction": "Scientific literature retrieval has evolved toward evidence-grounded synthesis [Paper A, p. 1].",
                "research_background": "Traditional keyword search struggles with semantic synonyms [Paper A, p. 1].",
                "related_studies": "Prior studies compare graph expansion and reranking [Paper A, p. 2].",
                "methodological_analysis": "Dense bi-encoders and hybrid pipelines dominate recent setups [Paper A, p. 2].",
                "comparative_synthesis": "Graph-based retrieval achieves higher multi-hop recall [Paper A, p. 3].",
                "common_findings": "Table extraction consistently improves quantitative QA [Paper A, p. 3].",
                "conflicting_findings": "Optimal chunk size varies across benchmarks [Paper A, p. 2].",
                "research_limitations": "Monolingual dataset bias limits generalization [Paper A, p. 3].",
                "research_gaps": "Cross-lingual evaluation remains a clear gap within this collection [Paper A, p. 3].",
                "future_directions": "Future work should unify graph retrieval with multilingual models [Paper A, p. 3].",
                "conclusion": "Evidence-grounded RAG pipelines provide verifiable synthesis across papers [Paper A, p. 3].",
                "citations_used": [
                    {
                        "document_id": p1_id,
                        "paper_title": "Paper A",
                        "pages_referenced": [1, 2, 3],
                        "citation_label": "[Paper A, p. 1-3]",
                    }
                ],
                "unsupported_claims": [],
            }
            return LLMResponse(content=json.dumps(payload), model=model, provider=self.provider_name)

        if "_SingleSectionRegenLLM" in usr_txt or "section_content" in usr_txt:
            return LLMResponse(
                content=json.dumps({"section_content": "Refined literature review section with updated synthesis [Paper A, p. 2]."}),
                model=model,
                provider=self.provider_name,
            )

        if "KnowledgeGraphExtractionLLM" in usr_txt or "entity_type" in usr_txt:
            payload = {
                "entities": [
                    {"name": "SciBERT", "entity_type": "algorithm", "description": "Scientific transformer", "page_number": 2, "evidence_quote": "SciBERT encoder"},
                    {"name": "SciFact", "entity_type": "dataset", "description": "Claim verification dataset", "page_number": 2, "evidence_quote": "evaluated on SciFact"},
                    {"name": "English corpus bias", "entity_type": "limitation", "description": "Monolingual evaluation", "page_number": 3, "evidence_quote": "English papers"},
                ],
                "relationships": [
                    {
                        "source_name": "Graph-Enhanced Academic Retrieval",
                        "source_type": "paper",
                        "target_name": "SciFact",
                        "target_type": "dataset",
                        "relationship_type": "EVALUATED_ON",
                        "page_number": 2,
                        "evidence_quote": "evaluated on SciFact",
                    },
                    {
                        "source_name": "Graph-Enhanced Academic Retrieval",
                        "source_type": "paper",
                        "target_name": "SciBERT",
                        "target_type": "algorithm",
                        "relationship_type": "USES_MODEL",
                        "page_number": 2,
                        "evidence_quote": "SciBERT encoder",
                    },
                ],
            }
            return LLMResponse(content=json.dumps(payload), model=model, provider=self.provider_name)

        # Default RAG chat response
        return LLMResponse(
            content="Based on the retrieved evidence, the proposed pipeline achieves 88.4% F1 on SciFact [Paper A, p. 3].",
            model=model,
            provider=self.provider_name,
        )

    async def stream(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        tokens = ["Based on ", "the retrieved ", "evidence, ", "the pipeline achieves 88.4% F1 [Paper A, p. 3]."]
        for tok in tokens:
            yield tok


@pytest.fixture(scope="session")
def test_env_dir():
    tmp = Path(tempfile.mkdtemp(prefix="paperwise_test_"))
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture()
def test_settings(test_env_dir: Path, tmp_path: Path) -> Settings:
    db_path = tmp_path / "test_paperwise.db"
    upload_dir = tmp_path / "uploads"
    chroma_dir = tmp_path / "chroma"
    upload_dir.mkdir(parents=True, exist_ok=True)
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        DATABASE_URL=f"sqlite:///{db_path.as_posix()}",
        UPLOAD_DIR=str(upload_dir),
        CHROMA_DIR=str(chroma_dir),
        SECRET_KEY="test-secret-key-at-least-32-chars-long",
        LLM_PROVIDER="gemini",
        LLM_MODEL="gemini-2.5-flash",
        GEMINI_API_KEY="test-key",
        EMBEDDING_PROVIDER="deterministic_test",
    )


@pytest.fixture()
def test_client(test_settings: Settings, monkeypatch):
    engine = create_engine(
        test_settings.DATABASE_URL,
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, _):
        c = dbapi_connection.cursor()
        c.execute("PRAGMA foreign_keys=ON;")
        c.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_provider = ScriptedTestLLMProvider()
    test_vs = VectorStoreService(settings=test_settings, embedder=DeterministicTestEmbedder())
    test_llm_engine = LLMIntelligenceEngine(settings=test_settings, provider=test_provider)

    # Patch settings, SessionLocal, vector store, and LLM engine across API modules
    import app.config as cfg_mod
    import app.database as db_mod
    import app.api.documents as docs_api
    import app.api.research as res_api
    import app.api.comparison as comp_api
    import app.api.gaps as gaps_api
    import app.api.literature as lit_api
    import app.api.chat as chat_api
    import app.api.knowledge_graph as kg_api
    import app.api.settings as settings_api

    monkeypatch.setattr(cfg_mod, "get_settings", lambda: test_settings)
    monkeypatch.setattr(docs_api, "get_settings", lambda: test_settings)
    monkeypatch.setattr(docs_api, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(docs_api, "_get_vector_store", lambda: test_vs)
    monkeypatch.setattr(
        docs_api,
        "run_document_processing_pipeline",
        lambda doc_id: _original_pipeline_with_vs(doc_id, test_vs, TestingSessionLocal, test_settings),
    )

    monkeypatch.setattr(res_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(comp_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(gaps_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(lit_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(kg_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(settings_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(chat_api, "get_llm_engine", lambda: test_llm_engine)
    monkeypatch.setattr(chat_api, "SessionLocal", TestingSessionLocal)

    from app.services.rag_pipeline import RAGPipeline
    monkeypatch.setattr(
        chat_api,
        "_get_rag_pipeline",
        lambda: RAGPipeline(vector_store=test_vs, llm_engine=test_llm_engine, settings=test_settings),
    )

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {
            "client": client,
            "settings": test_settings,
            "vector_store": test_vs,
            "llm_provider": test_provider,
            "session_factory": TestingSessionLocal,
        }
    app.dependency_overrides.clear()
    engine.dispose()


def _original_pipeline_with_vs(doc_id: str, vs: VectorStoreService, session_factory, settings: Settings):
    """Run real PDF extraction + chunking + ChromaDB indexing using isolated test DB & test embedder."""
    from datetime import datetime, timezone
    from app.models.models import Document, DocumentChunk, DocumentMetadata
    from app.services.pdf_processor import process_pdf_file

    db = session_factory()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return
        processed = process_pdf_file(
            pdf_path=Path(doc.stored_path),
            document_id=doc.id,
            original_filename=doc.filename,
            chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
            chunk_overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
        )
        doc.page_count = processed.page_count
        doc.ocr_used = processed.ocr_pages_count
        db.add(
            DocumentMetadata(
                document_id=doc.id,
                title=processed.title,
                authors=processed.authors,
                publication_year=processed.publication_year,
                abstract=processed.abstract,
                keywords=processed.keywords,
                tables_count=len(processed.tables),
                extracted_tables=processed.tables,
                headings=processed.headings,
            )
        )
        chroma_items = []
        for ch in processed.chunks:
            cid = f"{doc.id}_chunk_{ch.chunk_index}"
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    user_id=doc.user_id,
                    workspace_id=doc.workspace_id,
                    chunk_index=ch.chunk_index,
                    page_number=ch.page_number,
                    section_heading=ch.section_heading,
                    content=ch.content,
                    token_count=ch.token_count,
                    chroma_id=cid,
                    metadata_json=ch.metadata,
                )
            )
            chroma_items.append(
                {
                    "chroma_id": cid,
                    "content": ch.content,
                    "user_id": doc.user_id,
                    "workspace_id": doc.workspace_id,
                    "document_id": doc.id,
                    "document_title": processed.title,
                    "page_number": ch.page_number,
                    "chunk_index": ch.chunk_index,
                    "section_heading": ch.section_heading or "",
                }
            )
        vs.index_chunks(chroma_items)
        doc.processing_status = "completed"
        doc.processing_stage = "Ready for research intelligence"
        doc.processing_progress = 100
        doc.processed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if doc:
            doc.processing_status = "failed"
            doc.error_message = str(exc)
            db.commit()
    finally:
        db.close()
