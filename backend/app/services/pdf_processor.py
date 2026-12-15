from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
import pdfplumber
from PIL import Image
import pytesseract

from app.core.logging import logger
from app.core.security import sanitize_untrusted_text
from app.services.llm.base import TokenBudgeter


class PDFValidationError(ValueError):
    """Raised when an uploaded file is not a valid or readable PDF."""


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    headings: List[str] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    ocr_applied: bool = False


@dataclass
class ChunkRecord:
    chunk_index: int
    page_number: int
    section_heading: Optional[str]
    content: str
    token_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProcessedDocumentData:
    page_count: int
    file_hash: str
    ocr_pages_count: int
    pages: List[ExtractedPage]
    headings: List[Dict[str, Any]]
    tables: List[Dict[str, Any]]
    title: str
    authors: List[str]
    publication_year: Optional[int]
    abstract: Optional[str]
    keywords: List[str]
    chunks: List[ChunkRecord]


def validate_pdf_bytes(data: bytes, max_size_bytes: int) -> str:
    if not data:
        raise PDFValidationError("Uploaded PDF file is empty.")
    if len(data) > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise PDFValidationError(f"PDF exceeds maximum allowed size of {max_mb} MB.")
    if not data.lstrip().startswith(b"%PDF-"):
        raise PDFValidationError("Invalid file signature. Please upload a valid PDF document.")
    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            if doc.page_count == 0:
                raise PDFValidationError("PDF contains zero pages.")
    except PDFValidationError:
        raise
    except Exception as exc:
        raise PDFValidationError(f"Corrupted or unreadable PDF: {exc}") from exc
    return hashlib.sha256(data).hexdigest()


def clean_extracted_text(text: str) -> str:
    if not text:
        return ""
    # Rejoin words hyphenated across line breaks
    cleaned = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Collapse excessive newlines while keeping paragraph breaks
    cleaned = re.sub(r"\r\n?", "\n", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return sanitize_untrusted_text(cleaned.strip())


def _extract_headings_from_fitz_page(page: fitz.Page) -> List[str]:
    headings: List[str] = []
    try:
        text_dict = page.get_text("dict")
        sizes: List[float] = []
        spans_data: List[Tuple[float, int, str]] = []
        for block in text_dict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                line_text = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                if not line_text or len(line_text) > 140:
                    continue
                line_sizes = [float(s.get("size", 10.0)) for s in line.get("spans", []) if s.get("text", "").strip()]
                line_flags = [int(s.get("flags", 0)) for s in line.get("spans", []) if s.get("text", "").strip()]
                if line_sizes:
                    avg_size = sum(line_sizes) / len(line_sizes)
                    is_bold = any(f & 16 for f in line_flags)
                    sizes.append(avg_size)
                    spans_data.append((avg_size, 1 if is_bold else 0, line_text))

        if not sizes:
            return headings
        sorted_sizes = sorted(sizes)
        median_size = sorted_sizes[len(sorted_sizes) // 2]

        for size, is_bold, txt in spans_data:
            if len(txt) < 3 or re.fullmatch(r"[\d.\s]+", txt):
                continue
            looks_like_numbered_section = bool(re.match(r"^(\d+(\.\d+)*|[IVX]+)\s+[A-Z]", txt))
            if size >= median_size * 1.12 or (is_bold and (looks_like_numbered_section or len(txt.split()) <= 8)):
                if txt not in headings:
                    headings.append(txt)
    except Exception as exc:
        logger.debug("Heading detection failed on page: %s", exc)
    return headings[:15]


def _ocr_fitz_page(page: fitz.Page) -> Tuple[str, bool]:
    """Render page to image and run Tesseract OCR. Gracefully handles missing binary."""
    try:
        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text = pytesseract.image_to_string(img)
        return clean_extracted_text(text), True
    except pytesseract.TesseractNotFoundError:
        logger.warning(
            "Tesseract binary is not installed on the system; OCR skipped for scanned page %s.",
            page.number + 1,
        )
        return "", False
    except Exception as exc:
        logger.warning("OCR failed on page %s: %s", page.number + 1, exc)
        return "", False


def _format_table_as_markdown(rows: List[List[Optional[str]]]) -> str:
    if not rows:
        return ""
    cleaned_rows = [
        [re.sub(r"\s+", " ", (cell or "").strip()) for cell in row]
        for row in rows
        if any((cell or "").strip() for cell in row)
    ]
    if not cleaned_rows:
        return ""
    col_count = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (col_count - len(r)) for r in cleaned_rows]
    header = "| " + " | ".join(padded[0]) + " |"
    sep = "| " + " | ".join(["---"] * col_count) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n".join([header, sep] + body)


def _infer_baseline_metadata(
    doc_meta: Dict[str, Any],
    first_page_text: str,
    first_page_headings: List[str],
    fallback_filename: str,
) -> Tuple[str, List[str], Optional[int], Optional[str], List[str]]:
    raw_title = (doc_meta.get("title") or "").strip()
    if not raw_title or raw_title.lower() in {"untitled", "microsoft word", "document"}:
        if first_page_headings:
            raw_title = first_page_headings[0]
        else:
            lines = [ln.strip() for ln in first_page_text.splitlines() if len(ln.strip()) > 8]
            raw_title = lines[0][:250] if lines else Path(fallback_filename).stem.replace("_", " ")

    raw_author = (doc_meta.get("author") or "").strip()
    authors = [a.strip() for a in re.split(r"[,;]+|\band\b", raw_author) if a.strip()] if raw_author else []

    year: Optional[int] = None
    raw_creation = doc_meta.get("creationDate") or ""
    meta_year = re.search(r"(?:D:)?(19[89]\d|20[0-3]\d)", raw_creation)
    if meta_year:
        year = int(meta_year.group(1))
    else:
        text_years = re.findall(r"\b(19[89]\d|20[0-3]\d)\b", first_page_text[:1500])
        if text_years:
            year = int(text_years[0])

    abstract: Optional[str] = None
    abs_match = re.search(
        r"(?is)\babstract\b[:\s\n]+(.{80,2200}?)(?=\n\s*(?:1\.?\s+introduction|keywords|index terms|introduction)\b)",
        first_page_text,
    )
    if abs_match:
        abstract = clean_extracted_text(abs_match.group(1))

    keywords: List[str] = []
    kw_match = re.search(r"(?im)(?:keywords|index terms)[:\s\-]+(.+)", first_page_text[:3500])
    if kw_match:
        raw_kw = kw_match.group(1).split("\n")[0]
        keywords = [k.strip(" .;") for k in re.split(r"[,;·•]+", raw_kw) if 2 <= len(k.strip()) <= 60][:12]

    return raw_title[:500], authors[:15], year, abstract, keywords


def chunk_pages(
    pages: List[ExtractedPage],
    document_id: str,
    document_title: str,
    chunk_size_tokens: int = 450,
    chunk_overlap_tokens: int = 75,
) -> List[ChunkRecord]:
    """
    Split extracted pages into overlapping, token-aware chunks while preserving
    page numbers and nearest section headings.
    """
    chunks: List[ChunkRecord] = []
    chunk_idx = 0
    current_heading: Optional[str] = None

    for page in pages:
        page_text = page.text.strip()
        if page.tables:
            table_texts = [f"\n[Table on Page {page.page_number}]\n{t['markdown']}" for t in page.tables if t.get("markdown")]
            if table_texts:
                page_text = (page_text + "\n" + "\n".join(table_texts)).strip()

        if not page_text:
            continue

        if page.headings:
            current_heading = page.headings[0]

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", page_text) if p.strip()]
        buffer_parts: List[str] = []
        buffer_tokens = 0

        def flush_buffer() -> None:
            nonlocal chunk_idx, buffer_parts, buffer_tokens
            if not buffer_parts:
                return
            combined = "\n\n".join(buffer_parts).strip()
            if not combined:
                buffer_parts = []
                buffer_tokens = 0
                return
            tok_count = TokenBudgeter.estimate_tokens(combined)
            chunks.append(
                ChunkRecord(
                    chunk_index=chunk_idx,
                    page_number=page.page_number,
                    section_heading=current_heading,
                    content=combined,
                    token_count=tok_count,
                    metadata={
                        "document_id": document_id,
                        "document_title": document_title,
                        "page_number": page.page_number,
                        "chunk_index": chunk_idx,
                        "section_heading": current_heading or "",
                    },
                )
            )
            chunk_idx += 1

            # Retain trailing overlap
            if chunk_overlap_tokens > 0:
                overlap_parts: List[str] = []
                overlap_toks = 0
                for part in reversed(buffer_parts):
                    pt = TokenBudgeter.estimate_tokens(part)
                    if overlap_toks + pt > chunk_overlap_tokens and overlap_parts:
                        break
                    overlap_parts.insert(0, part)
                    overlap_toks += pt
                buffer_parts = overlap_parts
                buffer_tokens = overlap_toks
            else:
                buffer_parts = []
                buffer_tokens = 0

        for para in paragraphs:
            if page.headings and para in page.headings:
                current_heading = para
            para_tokens = TokenBudgeter.estimate_tokens(para)

            # Split overly long single paragraphs by sentences
            if para_tokens > chunk_size_tokens:
                sentences = re.split(r"(?<=[.!?])\s+", para)
                for sent in sentences:
                    st = TokenBudgeter.estimate_tokens(sent)
                    if buffer_tokens + st > chunk_size_tokens and buffer_parts:
                        flush_buffer()
                    buffer_parts.append(sent)
                    buffer_tokens += st
                continue

            if buffer_tokens + para_tokens > chunk_size_tokens and buffer_parts:
                flush_buffer()
            buffer_parts.append(para)
            buffer_tokens += para_tokens

        if buffer_parts:
            # Flush remaining buffer without retaining overlap across page flush
            combined = "\n\n".join(buffer_parts).strip()
            if combined:
                chunks.append(
                    ChunkRecord(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        section_heading=current_heading,
                        content=combined,
                        token_count=TokenBudgeter.estimate_tokens(combined),
                        metadata={
                            "document_id": document_id,
                            "document_title": document_title,
                            "page_number": page.page_number,
                            "chunk_index": chunk_idx,
                            "section_heading": current_heading or "",
                        },
                    )
                )
                chunk_idx += 1

    return chunks


def process_pdf_file(
    pdf_path: Path,
    document_id: str,
    original_filename: str,
    chunk_size_tokens: int = 450,
    chunk_overlap_tokens: int = 75,
) -> ProcessedDocumentData:
    raw_bytes = pdf_path.read_bytes()
    file_hash = hashlib.sha256(raw_bytes).hexdigest()

    pages: List[ExtractedPage] = []
    all_headings: List[Dict[str, Any]] = []
    all_tables: List[Dict[str, Any]] = []
    ocr_pages_count = 0

    with fitz.open(str(pdf_path)) as fitz_doc:
        page_count = fitz_doc.page_count
        pdf_meta = fitz_doc.metadata or {}

        plumber_tables_by_page: Dict[int, List[Dict[str, Any]]] = {}
        try:
            with pdfplumber.open(str(pdf_path)) as plumber_doc:
                for p_idx, p_page in enumerate(plumber_doc.pages):
                    p_num = p_idx + 1
                    raw_tables = p_page.extract_tables() or []
                    formatted = []
                    for t_idx, rows in enumerate(raw_tables):
                        md = _format_table_as_markdown(rows)
                        if md:
                            entry = {
                                "page_number": p_num,
                                "table_index": t_idx,
                                "rows_count": len(rows),
                                "markdown": md,
                            }
                            formatted.append(entry)
                            all_tables.append(entry)
                    if formatted:
                        plumber_tables_by_page[p_num] = formatted
        except Exception as exc:
            logger.warning("PDFPlumber table extraction warning for %s: %s", original_filename, exc)

        for idx in range(page_count):
            page_num = idx + 1
            fitz_page = fitz_doc[idx]
            raw_text = clean_extracted_text(fitz_page.get_text("text"))
            headings = _extract_headings_from_fitz_page(fitz_page)
            ocr_applied = False

            # Run OCR if page has virtually no selectable text
            if len(raw_text) < 30:
                ocr_text, did_ocr = _ocr_fitz_page(fitz_page)
                if did_ocr and len(ocr_text) > len(raw_text):
                    raw_text = ocr_text
                    ocr_applied = True
                    ocr_pages_count += 1

            for h in headings:
                all_headings.append({"page_number": page_num, "heading": h})

            pages.append(
                ExtractedPage(
                    page_number=page_num,
                    text=raw_text,
                    headings=headings,
                    tables=plumber_tables_by_page.get(page_num, []),
                    ocr_applied=ocr_applied,
                )
            )

    first_text = pages[0].text if pages else ""
    first_headings = pages[0].headings if pages else []
    title, authors, year, abstract, keywords = _infer_baseline_metadata(
        pdf_meta, first_text, first_headings, original_filename
    )

    chunks = chunk_pages(
        pages=pages,
        document_id=document_id,
        document_title=title,
        chunk_size_tokens=chunk_size_tokens,
        chunk_overlap_tokens=chunk_overlap_tokens,
    )

    if not chunks:
        raise PDFValidationError(
            "No readable text could be extracted from this PDF (and OCR yielded no text)."
        )

    return ProcessedDocumentData(
        page_count=page_count,
        file_hash=file_hash,
        ocr_pages_count=ocr_pages_count,
        pages=pages,
        headings=all_headings,
        tables=all_tables,
        title=title,
        authors=authors,
        publication_year=year,
        abstract=abstract,
        keywords=keywords,
        chunks=chunks,
    )
