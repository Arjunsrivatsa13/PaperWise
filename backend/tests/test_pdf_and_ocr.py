from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from app.services.pdf_processor import (
    PDFValidationError,
    process_pdf_file,
    validate_pdf_bytes,
)
from tests.conftest import create_sample_academic_pdf, create_scanned_image_pdf


def test_real_academic_pdf_extraction_tables_and_chunking(tmp_path: Path):
    pdf_path = create_sample_academic_pdf(
        path=tmp_path / "paper_a.pdf",
        title="Graph-Enhanced Academic Retrieval",
        authors="Alice Smith, Bob Lee",
        year=2025,
        abstract="We propose graph-enhanced retrieval over scholarly corpora with explicit citation mapping.",
        methodology_text="Our method combines dense SciBERT embeddings with citation graph expansion across pages.",
        results_text="Experiments on SciFact show 88.4% F1, outperforming BM25 at 79.1% F1.",
        limitations_text="Evaluated primarily on English computer science papers; cross-lingual tests are future work.",
        table_rows=[
            ["Model", "Dataset", "F1 Score"],
            ["BM25", "SciFact", "79.1%"],
            ["GraphRAG", "SciFact", "88.4%"],
        ],
    )

    processed = process_pdf_file(
        pdf_path=pdf_path,
        document_id="doc-test-1",
        original_filename="paper_a.pdf",
        chunk_size_tokens=120,
        chunk_overlap_tokens=25,
    )

    assert processed.page_count == 3
    assert "Graph-Enhanced Academic Retrieval" in processed.title
    assert processed.publication_year == 2025
    assert len(processed.tables) >= 1
    assert "88.4%" in processed.tables[0]["markdown"]
    assert len(processed.chunks) >= 3
    page_numbers = {c.page_number for c in processed.chunks}
    assert page_numbers == {1, 2, 3}
    assert all(c.metadata["document_id"] == "doc-test-1" for c in processed.chunks)


def test_ocr_fallback_on_scanned_pdf(tmp_path: Path, monkeypatch):
    scanned_path = create_scanned_image_pdf(tmp_path / "scanned.pdf")

    import app.services.pdf_processor as pdf_proc

    monkeypatch.setattr(
        pdf_proc.pytesseract,
        "image_to_string",
        lambda _img: "Abstract: This scanned paper introduces Optical Citation Parsing for archival PDFs.",
    )

    processed = process_pdf_file(
        pdf_path=scanned_path,
        document_id="doc-ocr-1",
        original_filename="scanned.pdf",
    )
    assert processed.ocr_pages_count == 1
    assert "Optical Citation Parsing" in processed.pages[0].text


def test_invalid_and_empty_pdf_validation(tmp_path: Path):
    with pytest.raises(PDFValidationError):
        validate_pdf_bytes(b"", 1024 * 1024)

    with pytest.raises(PDFValidationError):
        validate_pdf_bytes(b"NOT_A_PDF_CONTENT", 1024 * 1024)

    with pytest.raises(PDFValidationError):
        validate_pdf_bytes(b"%PDF-1.4\n1 0 obj", 5)  # Exceeds size limit

    empty_text_pdf = tmp_path / "blank.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(empty_text_pdf))
    doc.close()

    with pytest.raises(PDFValidationError):
        process_pdf_file(empty_text_pdf, "doc-blank", "blank.pdf")


def test_creation_date_year_extraction_without_text_year(tmp_path: Path):
    pdf_path = tmp_path / "meta_year.pdf"
    doc = fitz.open()
    doc.set_metadata({"title": "Metadata Year Paper", "creationDate": "D:20260115120000Z"})
    p = doc.new_page()
    p.insert_text((50, 80), "This study evaluates sparse neural indexing without printing any calendar year.")
    doc.save(str(pdf_path))
    doc.close()

    processed = process_pdf_file(pdf_path, "doc-year", "meta_year.pdf")
    assert processed.publication_year == 2026
