import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  FileText,
  LayoutGrid,
  List,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { apiRequest, fetchBlobUrl, uploadFilesWithProgress } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { DocumentItem, DocumentPreview } from '../types';
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Modal,
  PageHeader,
} from '../components/ui/DesignSystem';

export const MyPapersPage: React.FC = () => {
  const { activeWorkspace, refreshWorkspaces, pushToast } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState<'list' | 'grid'>('list');
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewTab, setPreviewTab] = useState<'pages' | 'pdf' | 'tables' | 'headings'>('pages');
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewData, setPreviewData] = useState<DocumentPreview | null>(null);
  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null);
  const [pdfBlobUrl, setPdfBlobUrl] = useState<string | null>(null);

  const [deleteTarget, setDeleteTarget] = useState<DocumentItem | null>(null);
  const [deleting, setDeleting] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchDocs = useCallback(async () => {
    if (!activeWorkspace) return;
    try {
      const list = await apiRequest<DocumentItem[]>(
        `/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`,
      );
      setDocs(list);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to load documents', 'error');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, pushToast]);

  useEffect(() => {
    setLoading(true);
    void fetchDocs();
  }, [fetchDocs]);

  useEffect(() => {
    const hasPending = docs.some(
      (d) => d.processing_status === 'queued' || d.processing_status === 'processing',
    );
    if (!hasPending || !activeWorkspace) return;

    let cancelled = false;
    let consecutiveFailures = 0;
    let timerId: number | undefined;

    const poll = async () => {
      if (cancelled) return;
      try {
        const list = await apiRequest<DocumentItem[]>(
          `/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`,
        );
        if (cancelled) return;
        consecutiveFailures = 0;
        setDocs(list);
        const stillPending = list.some(
          (d) => d.processing_status === 'queued' || d.processing_status === 'processing',
        );
        if (stillPending) {
          timerId = window.setTimeout(() => void poll(), 2500);
        }
      } catch (err) {
        if (cancelled) return;
        consecutiveFailures += 1;
        if (consecutiveFailures === 3) {
          pushToast(
            err instanceof Error ? err.message : 'Temporary connection issue while checking processing status.',
            'error',
          );
        }
        const backoffMs = Math.min(15000, 2500 * Math.pow(2, consecutiveFailures - 1));
        timerId = window.setTimeout(() => void poll(), backoffMs);
      }
    };

    timerId = window.setTimeout(() => void poll(), 2500);
    return () => {
      cancelled = true;
      if (timerId !== undefined) window.clearTimeout(timerId);
    };
  }, [docs, activeWorkspace, pushToast]);

  useEffect(() => {
    return () => {
      if (pdfBlobUrl) URL.revokeObjectURL(pdfBlobUrl);
    };
  }, [pdfBlobUrl]);

  const handleFilesSelected = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0 || !activeWorkspace) return;
    const allFiles = Array.from(fileList);
    const pdfs = allFiles.filter((f) => f.name.toLowerCase().endsWith('.pdf'));
    if (pdfs.length === 0) {
      pushToast('Please select valid PDF (.pdf) files.', 'error');
      return;
    }
    if (pdfs.length < allFiles.length) {
      pushToast(`Skipped ${allFiles.length - pdfs.length} non-PDF file(s). Only .pdf files are supported.`, 'error');
    }

    const formData = new FormData();
    formData.append('workspace_id', activeWorkspace.id);
    for (const file of pdfs) {
      formData.append('files', file);
    }

    setUploading(true);
    setUploadProgress(0);
    try {
      await uploadFilesWithProgress('/api/documents/upload', formData, (pct) => setUploadProgress(pct));
      pushToast(`Uploaded ${pdfs.length} PDF(s). Extraction & ChromaDB indexing started.`, 'success');
      await fetchDocs();
      await refreshWorkspaces();
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Upload failed', 'error');
    } finally {
      setUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleOpenPreview = async (doc: DocumentItem) => {
    if (pdfBlobUrl) {
      URL.revokeObjectURL(pdfBlobUrl);
      setPdfBlobUrl(null);
    }
    setPreviewDoc(doc);
    setPreviewTab('pages');
    setPreviewOpen(true);
    setPreviewLoading(true);
    setPreviewData(null);
    try {
      const [data, blobUrl] = await Promise.all([
        apiRequest<DocumentPreview>(`/api/documents/${doc.id}/preview`),
        fetchBlobUrl(`/api/documents/${doc.id}/file`).catch(() => null),
      ]);
      setPreviewData(data);
      setPdfBlobUrl(blobUrl);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Could not load document preview', 'error');
      setPreviewOpen(false);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleRetry = async (docId: string) => {
    try {
      await apiRequest(`/api/documents/${docId}/retry`, { method: 'POST' });
      pushToast('Re-queued PDF processing.', 'info');
      await fetchDocs();
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Retry failed', 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await apiRequest(`/api/documents/${deleteTarget.id}`, { method: 'DELETE' });
      pushToast(`Deleted "${deleteTarget.doc_metadata?.title || deleteTarget.filename}".`, 'success');
      setDeleteTarget(null);
      await fetchDocs();
      await refreshWorkspaces();
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete document', 'error');
    } finally {
      setDeleting(false);
    }
  };

  const filteredDocs = docs.filter((d) => {
    const matchesStatus = statusFilter === 'all' || d.processing_status === statusFilter;
    const text = `${d.filename} ${d.doc_metadata?.title || ''} ${(d.doc_metadata?.authors || []).join(' ')} ${(d.doc_metadata?.keywords || []).join(' ')}`.toLowerCase();
    const matchesSearch = !searchTerm.trim() || text.includes(searchTerm.toLowerCase());
    return matchesStatus && matchesSearch;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="RESEARCH LIBRARY"
        title="My Papers"
        subtitle="Ingest multi-page academic PDFs with PyMuPDF, PDFPlumber table extraction, Tesseract OCR fallback, and ChromaDB indexing."
        actions={
          <Button onClick={() => fileInputRef.current?.click()} loading={uploading}>
            <UploadCloud className="h-4 w-4" aria-hidden="true" />
            Upload PDFs
          </Button>
        }
      />

      {/* Precision Ingestion Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          void handleFilesSelected(e.dataTransfer.files);
        }}
        className={`relative overflow-hidden rounded-2xl border-2 border-dashed p-7 text-center transition-all ${
          dragActive
            ? 'border-[#7047D7] bg-[#F4EEFF]/80 scale-[1.005]'
            : 'border-[#E9E2F3] pw-aurora-light hover:border-[#8C62E8]'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="visually-hidden"
          id="pdf-upload-input"
          onChange={(e) => void handleFilesSelected(e.target.files)}
        />
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FFFFFF] border border-[#E9E2F3] text-[#7047D7] shadow-xs">
          <UploadCloud className="h-6 w-6" aria-hidden="true" />
        </div>
        <h2 className="font-editorial mt-3 text-xl font-semibold text-[#28243A]">
          Drop research manuscripts here
        </h2>
        <p className="mt-1 text-xs text-[#817B91]">
          Multi-PDF upload (up to 50 MB each) · Preserves page boundaries, tables, and section hierarchies
        </p>
        <div className="mt-4">
          <Button variant="secondary" size="sm" onClick={() => fileInputRef.current?.click()} disabled={uploading}>
            Select Files from Computer
          </Button>
        </div>

        {uploading && (
          <div className="mx-auto mt-5 max-w-md">
            <div className="flex justify-between text-xs font-medium text-[#7047D7] mb-1">
              <span>Uploading papers...</span>
              <span className="font-mono-tech">{uploadProgress}%</span>
            </div>
            <progress
              value={uploadProgress}
              max={100}
              className="w-full h-2 rounded-full overflow-hidden accent-[#7047D7]"
            />
          </div>
        )}
      </div>

      {/* Filter & View Bar */}
      <search className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="h-4 w-4 text-[#817B91] absolute left-3.5 top-1/2 -translate-y-1/2" aria-hidden="true" />
          <label htmlFor="paper-search" className="visually-hidden">Search papers</label>
          <input
            id="paper-search"
            type="search"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter by title, author, keyword, or filename..."
            className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] pl-10 pr-3.5 py-2.5 text-sm text-[#28243A]"
          />
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="status-filter" className="text-xs font-medium text-[#817B91]">Status:</label>
          <select
            id="status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3 py-2 text-xs font-medium text-[#28243A]"
          >
            <option value="all">All ({docs.length})</option>
            <option value="completed">Completed</option>
            <option value="processing">Processing</option>
            <option value="failed">Failed</option>
          </select>

          <div className="inline-flex rounded-xl border border-[#E9E2F3] bg-[#FAF8FF] p-0.5">
            <button
              type="button"
              aria-label="List view"
              aria-pressed={viewMode === 'list'}
              onClick={() => setViewMode('list')}
              className={`rounded-lg p-1.5 ${viewMode === 'list' ? 'bg-[#FFFFFF] text-[#7047D7] shadow-xs' : 'text-[#817B91]'}`}
            >
              <List className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              aria-label="Grid view"
              aria-pressed={viewMode === 'grid'}
              onClick={() => setViewMode('grid')}
              className={`rounded-lg p-1.5 ${viewMode === 'grid' ? 'bg-[#FFFFFF] text-[#7047D7] shadow-xs' : 'text-[#817B91]'}`}
            >
              <LayoutGrid className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </search>

      {/* Document Collection */}
      {loading ? (
        <Card className="py-12 text-center text-sm text-[#817B91]">Loading workspace papers...</Card>
      ) : filteredDocs.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No matching research papers"
          description="Upload academic PDFs above to extract knowledge, generate embeddings, and unlock multi-paper synthesis."
        />
      ) : (
        <div className={viewMode === 'grid' ? 'grid grid-cols-1 md:grid-cols-2 gap-4' : 'space-y-3'}>
          {filteredDocs.map((doc) => {
            const title = doc.doc_metadata?.title || doc.filename;
            const sizeMb = (doc.file_size_bytes / (1024 * 1024)).toFixed(2);
            return (
              <Card key={doc.id} className="p-4 hover:border-[#8C62E8] transition-all flex flex-col justify-between gap-4">
                <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-[#28243A]">{title}</h2>
                      <Badge
                        tone={
                          doc.processing_status === 'completed'
                            ? 'success'
                            : doc.processing_status === 'failed'
                              ? 'danger'
                              : 'purple'
                        }
                      >
                        {doc.processing_status === 'completed' && (
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        )}
                        {doc.processing_status === 'failed' && (
                          <AlertCircle className="h-3 w-3" aria-hidden="true" />
                        )}
                        {doc.processing_status}
                      </Badge>
                      {doc.has_analysis && <Badge tone="pink">LLM Analyzed</Badge>}
                      {doc.ocr_used > 0 && <Badge tone="neutral">OCR ({doc.ocr_used}p)</Badge>}
                    </div>

                    <p className="font-mono-tech mt-1 text-[11px] text-[#817B91]">
                      {doc.filename} · {sizeMb} MB · {doc.page_count}p · {doc.chunk_count} chunks
                      {doc.doc_metadata?.publication_year ? ` · ${doc.doc_metadata.publication_year}` : ''}
                    </p>

                    {doc.doc_metadata?.authors && doc.doc_metadata.authors.length > 0 && (
                      <p className="mt-1.5 text-xs text-[#28243A]/80 truncate">
                        {doc.doc_metadata.authors.join(', ')}
                      </p>
                    )}

                    {doc.doc_metadata?.keywords && doc.doc_metadata.keywords.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {doc.doc_metadata.keywords.slice(0, 5).map((kw) => (
                          <span
                            key={kw}
                            className="rounded-md bg-[#FAF8FF] border border-[#E9E2F3] px-2 py-0.5 text-[10px] text-[#817B91]"
                          >
                            {kw}
                          </span>
                        ))}
                      </div>
                    )}

                    {(doc.processing_status === 'queued' || doc.processing_status === 'processing') && (
                      <div className="mt-3 max-w-md">
                        <div className="flex justify-between text-[11px] text-[#7047D7] mb-1">
                          <span>{doc.processing_stage}</span>
                          <span className="font-mono-tech">{doc.processing_progress}%</span>
                        </div>
                        <progress
                          value={doc.processing_progress}
                          max={100}
                          className="w-full h-1.5 rounded-full accent-[#7047D7]"
                        />
                      </div>
                    )}

                    {doc.processing_status === 'failed' && doc.error_message && (
                      <p className="mt-2 rounded-lg bg-[#FEF3F2] border border-[#FECDCA] px-3 py-1.5 text-xs text-[#B42318]">
                        Error: {doc.error_message}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {doc.processing_status === 'failed' && (
                      <Button variant="secondary" size="sm" onClick={() => void handleRetry(doc.id)}>
                        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                        Retry
                      </Button>
                    )}
                    {doc.processing_status === 'completed' && (
                      <>
                        <Button variant="secondary" size="sm" onClick={() => void handleOpenPreview(doc)}>
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          Preview
                        </Button>
                        <Link to={`/app/analysis?doc=${doc.id}`}>
                          <Button variant="accent" size="sm">
                            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                            Analyze
                          </Button>
                        </Link>
                      </>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Delete ${title}`}
                      onClick={() => setDeleteTarget(doc)}
                      className="text-[#817B91] hover:text-[#B4236C] hover:bg-[#FFF0F7]"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Rich 4-Tab Preview Modal */}
      <Modal
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        title={previewData?.title || previewDoc?.filename || 'Document Preview'}
        maxWidthClass="w-full max-w-5xl"
      >
        {previewLoading ? (
          <p className="py-12 text-center text-sm text-[#817B91]">Loading extracted PDF content...</p>
        ) : previewData ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E9E2F3] pb-3">
              <div className="flex flex-wrap items-center gap-1.5" role="tablist">
                {[
                  { id: 'pages' as const, label: `Extracted Pages (${previewData.pages.length})` },
                  { id: 'pdf' as const, label: 'Original PDF' },
                  { id: 'tables' as const, label: `Tables (${previewData.tables.length})` },
                  { id: 'headings' as const, label: `Outline (${previewDoc?.doc_metadata?.headings?.length || 0})` },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={previewTab === tab.id}
                    onClick={() => setPreviewTab(tab.id)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold border transition-colors ${
                      previewTab === tab.id
                        ? 'bg-[#F4EEFF] border-[#7047D7] text-[#7047D7]'
                        : 'bg-[#FAF8FF] border-[#E9E2F3] text-[#817B91] hover:text-[#28243A]'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
              <span className="font-mono-tech text-[11px] text-[#817B91]">
                {previewData.filename} · {previewData.page_count}p
              </span>
            </div>

            {previewTab === 'pages' && (
              <div className="space-y-4">
                {previewData.pages.map((p) => (
                  <div key={p.page_number} className="rounded-xl border border-[#E9E2F3] p-4 bg-[#FAF8FF]/50">
                    <span className="font-mono-tech inline-block rounded-md bg-[#F4EEFF] px-2 py-0.5 text-[11px] font-semibold text-[#7047D7] mb-2">
                      Page {p.page_number}
                    </span>
                    <p className="text-xs leading-relaxed text-[#28243A] whitespace-pre-wrap">
                      {p.text || '[No selectable text on this page]'}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {previewTab === 'pdf' && (
              <div className="rounded-xl border border-[#E9E2F3] overflow-hidden bg-[#FAF8FF]">
                {pdfBlobUrl ? (
                  <iframe
                    title={`Original PDF preview: ${previewData.title}`}
                    src={pdfBlobUrl}
                    className="w-full h-[65vh]"
                  />
                ) : (
                  <p className="py-12 text-center text-sm text-[#817B91]">
                    Original PDF viewer unavailable. Use Extracted Pages tab instead.
                  </p>
                )}
              </div>
            )}

            {previewTab === 'tables' && (
              <div className="space-y-3">
                {previewData.tables.length === 0 ? (
                  <p className="py-8 text-center text-sm text-[#817B91]">No tabular grids detected in this PDF.</p>
                ) : (
                  previewData.tables.map((t, idx) => (
                    <div key={idx} className="rounded-xl border border-[#E9E2F3] bg-[#FAF8FF] p-4">
                      <p className="font-mono-tech text-xs font-semibold text-[#7047D7] mb-2">
                        Page {t.page_number} · Table {t.table_index + 1} ({t.rows_count} rows)
                      </p>
                      <pre className="text-xs text-[#28243A] overflow-x-auto whitespace-pre-wrap">
                        <code>{t.markdown}</code>
                      </pre>
                    </div>
                  ))
                )}
              </div>
            )}

            {previewTab === 'headings' && (
              <div className="space-y-2">
                {!previewDoc?.doc_metadata?.headings?.length ? (
                  <p className="py-8 text-center text-sm text-[#817B91]">No section headings detected.</p>
                ) : (
                  previewDoc.doc_metadata.headings.map((h, i) => (
                    <div key={i} className="flex items-center justify-between rounded-xl border border-[#E9E2F3] px-3.5 py-2 text-xs">
                      <span className="font-medium text-[#28243A]">{h.heading}</span>
                      <Badge tone="purple">Page {h.page_number}</Badge>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void handleDelete()}
        loading={deleting}
        title="Delete research paper?"
        description={`This permanently removes "${deleteTarget?.doc_metadata?.title || deleteTarget?.filename}" along with its vector embeddings and structured analysis.`}
      />
    </div>
  );
};
