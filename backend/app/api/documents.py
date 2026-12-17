from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import fitz
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import logger
from app.core.security import get_current_user, safe_filename
from app.database import SessionLocal, get_db
from app.models.models import Document, DocumentChunk, DocumentMetadata, KnowledgeEntity, ResearchWorkspace, User
from app.schemas.document import (
    DocumentMetadataResponse,
    DocumentPreviewResponse,
    DocumentResponse,
    DocumentStatusResponse,
)
from app.services.embeddings import VectorStoreService
from app.services.pdf_processor import PDFValidationError, clean_extracted_text, process_pdf_file, validate_pdf_bytes

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def _get_vector_store() -> VectorStoreService:
    return VectorStoreService(get_settings())


def _to_document_response(doc: Document, db: Session) -> DocumentResponse:
    chunk_count = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.document_id == doc.id)
        .scalar()
        or 0
    )
    meta_resp = DocumentMetadataResponse.model_validate(doc.doc_metadata) if doc.doc_metadata else None
    return DocumentResponse(
        id=doc.id,
        workspace_id=doc.workspace_id,
        filename=doc.filename,
        file_size_bytes=doc.file_size_bytes,
        page_count=doc.page_count,
        processing_status=doc.processing_status,
        processing_stage=doc.processing_stage,
        processing_progress=doc.processing_progress,
        error_message=doc.error_message,
        ocr_used=doc.ocr_used,
        upload_date=doc.upload_date,
        processed_at=doc.processed_at,
        doc_metadata=meta_resp,
        has_analysis=doc.analysis is not None,
        chunk_count=int(chunk_count),
    )


def run_document_processing_pipeline(document_id: str, vector_store: Optional[VectorStoreService] = None) -> None:
    """
    Synchronous pipeline executed in FastAPI background worker thread:
    extracts text, headings, tables, runs OCR if scanned, chunks text, generates embeddings, stores in ChromaDB.
    """
    settings = get_settings()
    db = SessionLocal()
    vs = vector_store or VectorStoreService(settings)
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return

        doc.processing_status = "processing"
        doc.processing_stage = "Extracting text, headings, and tables"
        doc.processing_progress = 20
        doc.error_message = None
        db.commit()

        pdf_path = Path(doc.stored_path)
        processed = process_pdf_file(
            pdf_path=pdf_path,
            document_id=doc.id,
            original_filename=doc.filename,
            chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
            chunk_overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
        )

        doc.page_count = processed.page_count
        doc.ocr_used = processed.ocr_pages_count
        doc.processing_stage = "Saving metadata and text chunks"
        doc.processing_progress = 55
        db.commit()

        # Clear any old chunks/metadata on retry
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        old_meta = db.query(DocumentMetadata).filter(DocumentMetadata.document_id == doc.id).first()
        if old_meta:
            old_meta.title = processed.title
            old_meta.authors = processed.authors
            old_meta.publication_year = processed.publication_year
            old_meta.abstract = processed.abstract
            old_meta.keywords = processed.keywords
            old_meta.tables_count = len(processed.tables)
            old_meta.extracted_tables = processed.tables
            old_meta.headings = processed.headings
        else:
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
            chroma_id = f"{doc.id}_chunk_{ch.chunk_index}"
            db_chunk = DocumentChunk(
                document_id=doc.id,
                user_id=doc.user_id,
                workspace_id=doc.workspace_id,
                chunk_index=ch.chunk_index,
                page_number=ch.page_number,
                section_heading=ch.section_heading,
                content=ch.content,
                token_count=ch.token_count,
                chroma_id=chroma_id,
                metadata_json=ch.metadata,
            )
            db.add(db_chunk)
            chroma_items.append(
                {
                    "chroma_id": chroma_id,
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

        doc.processing_stage = "Generating embeddings"
        doc.processing_progress = 75
        db.commit()

        vs.delete_document(doc.id, doc.user_id)
        doc.processing_stage = "Indexing vectors in ChromaDB"
        doc.processing_progress = 85
        db.commit()

        vs.index_chunks(chroma_items)

        doc.processing_status = "completed"
        doc.processing_stage = "Ready for research intelligence"
        doc.processing_progress = 100
        doc.processed_at = datetime.now(timezone.utc)
        db.commit()
        logger.info("Document %s processed successfully (%d chunks).", doc.id, len(chroma_items))

    except Exception as exc:
        logger.exception("Document processing failed for %s: %s", document_id, exc)
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.processing_status = "failed"
            doc.processing_stage = "Processing failed"
            doc.processing_progress = 0
            doc.error_message = str(exc)[:1000]
            db.commit()
    finally:
        db.close()


@router.post("/upload", response_model=List[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    background_tasks: BackgroundTasks,
    workspace_id: str = Form(...),
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    ws = (
        db.query(ResearchWorkspace)
        .filter(ResearchWorkspace.id == workspace_id, ResearchWorkspace.user_id == current_user.id)
        .first()
    )
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No PDF files provided.")

    user_upload_dir = Path(settings.UPLOAD_DIR) / current_user.id
    user_upload_dir.mkdir(parents=True, exist_ok=True)

    created_docs: List[Document] = []
    for upload in files:
        orig_name = upload.filename or "paper.pdf"
        if not orig_name.lower().endswith(".pdf") and upload.content_type != "application/pdf":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type for '{orig_name}'. Only PDF files are accepted.",
            )

        # Read up to max_upload_size_bytes + 1 to fail fast on oversized files without exhausting RAM
        data = await upload.read(settings.max_upload_size_bytes + 1)
        try:
            file_hash = validate_pdf_bytes(data, settings.max_upload_size_bytes)
        except PDFValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{orig_name}: {exc}")

        doc_id = str(uuid.uuid4())
        stored_name = f"{doc_id}_{safe_filename(orig_name)}"
        stored_path = user_upload_dir / stored_name
        stored_path.write_bytes(data)

        doc = Document(
            id=doc_id,
            user_id=current_user.id,
            workspace_id=ws.id,
            filename=orig_name,
            stored_path=str(stored_path),
            file_size_bytes=len(data),
            file_hash=file_hash,
            processing_status="queued",
            processing_stage="Queued for extraction and indexing",
            processing_progress=5,
        )
        db.add(doc)
        created_docs.append(doc)

    db.commit()
    for doc in created_docs:
        db.refresh(doc)
        background_tasks.add_task(run_document_processing_pipeline, doc.id)

    return [_to_document_response(d, db) for d in created_docs]


@router.get("", response_model=List[DocumentResponse])
def list_documents(
    workspace_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document).filter(Document.user_id == current_user.id)
    if workspace_id:
        query = query.filter(Document.workspace_id == workspace_id)
    docs = query.order_by(Document.upload_date.desc()).all()
    return [_to_document_response(d, db) for d in docs]


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return _to_document_response(doc, db)


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
def get_document_status(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return DocumentStatusResponse.model_validate(doc)


@router.post("/{document_id}/retry", response_model=DocumentStatusResponse)
def retry_document_processing(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if not Path(doc.stored_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original PDF file not found on disk.")

    doc.processing_status = "queued"
    doc.processing_stage = "Re-queued for processing"
    doc.processing_progress = 5
    doc.error_message = None
    db.commit()
    db.refresh(doc)
    background_tasks.add_task(run_document_processing_pipeline, doc.id)
    return DocumentStatusResponse.model_validate(doc)


@router.get("/{document_id}/preview", response_model=DocumentPreviewResponse)
def preview_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    pdf_path = Path(doc.stored_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF file missing on server.")

    pages_preview = []
    # Map any OCR-extracted chunks by page so scanned PDFs preview cleanly
    ocr_chunks_by_page = {}
    for ch in (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    ):
        ocr_chunks_by_page.setdefault(ch.page_number, []).append(ch.content)

    with fitz.open(str(pdf_path)) as pdf_doc:
        for i in range(min(pdf_doc.page_count, 100)):
            page_num = i + 1
            txt = clean_extracted_text(pdf_doc[i].get_text("text"))
            if len(txt) < 30 and page_num in ocr_chunks_by_page:
                txt = "\n\n".join(ocr_chunks_by_page[page_num])
            pages_preview.append({"page_number": page_num, "text": txt})

    title = doc.doc_metadata.title if doc.doc_metadata else doc.filename
    tables = doc.doc_metadata.extracted_tables if doc.doc_metadata else []
    return DocumentPreviewResponse(
        id=doc.id,
        filename=doc.filename,
        title=title,
        page_count=doc.page_count or len(pages_preview),
        pages=pages_preview,
        tables=tables,
    )


@router.get("/{document_id}/file")
def download_original_pdf(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    pdf_path = Path(doc.stored_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF file missing on server.")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=doc.filename,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    _get_vector_store().delete_document(doc.id, current_user.id)

    # Preserve shared KnowledgeEntity nodes referenced by other papers in the workspace
    linked_entities = (
        db.query(KnowledgeEntity)
        .filter(KnowledgeEntity.workspace_id == doc.workspace_id, KnowledgeEntity.user_id == current_user.id)
        .all()
    )
    for ent in linked_entities:
        remaining_ev = [ev for ev in (ent.evidence or []) if ev.get("document_id") != doc.id]
        if len(remaining_ev) != len(ent.evidence or []):
            ent.evidence = remaining_ev
        if ent.document_id == doc.id:
            other_doc_id = next((ev.get("document_id") for ev in remaining_ev if ev.get("document_id")), None)
            if other_doc_id:
                ent.document_id = other_doc_id

    pdf_path = Path(doc.stored_path)
    if pdf_path.exists():
        try:
            pdf_path.unlink()
        except OSError as exc:
            logger.warning("Could not delete file %s: %s", pdf_path, exc)

    db.delete(doc)
    db.commit()
    return None
