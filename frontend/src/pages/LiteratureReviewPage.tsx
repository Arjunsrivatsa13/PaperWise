import React, { useCallback, useEffect, useState } from 'react';
import { BookOpen, Download, RefreshCw, Save, Trash2 } from 'lucide-react';
import { apiRequest, downloadBlob } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { DocumentItem, LiteratureReview } from '../types';
import { Badge, Button, Card, EmptyState, PageHeader } from '../components/ui/DesignSystem';

const SECTIONS: Array<{ key: string; label: string }> = [
  { key: 'introduction', label: '1. Introduction' },
  { key: 'research_background', label: '2. Research Background' },
  { key: 'related_studies', label: '3. Related Studies' },
  { key: 'methodological_analysis', label: '4. Methodological Analysis' },
  { key: 'comparative_synthesis', label: '5. Comparative Synthesis' },
  { key: 'common_findings', label: '6. Common Findings' },
  { key: 'conflicting_findings', label: '7. Conflicting Findings' },
  { key: 'research_limitations', label: '8. Research Limitations' },
  { key: 'research_gaps', label: '9. Research Gaps' },
  { key: 'future_directions', label: '10. Future Directions' },
  { key: 'conclusion', label: '11. Conclusion' },
];

export const LiteratureReviewPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [topic, setTopic] = useState('');
  const [scope, setScope] = useState('');
  const [orgStyle, setOrgStyle] = useState<'thematic' | 'chronological'>('thematic');
  const [reviews, setReviews] = useState<LiteratureReview[]>([]);
  const [activeReview, setActiveReview] = useState<LiteratureReview | null>(null);
  const [editedTitle, setEditedTitle] = useState('');
  const [editedSections, setEditedSections] = useState<Record<string, string>>({});
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [regenKey, setRegenKey] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState('');

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    const [docList, revList] = await Promise.all([
      apiRequest<DocumentItem[]>(`/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
      apiRequest<LiteratureReview[]>(`/api/literature?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
    ]);
    const completed = docList.filter((d) => d.processing_status === 'completed');
    setDocs(completed);
    setSelectedIds(completed.map((d) => d.id));
    setReviews(revList);
    if (revList.length > 0) {
      setActiveReview((curr) => {
        const match = curr ? revList.find((r) => r.id === curr.id) : null;
        const target = match || revList[0];
        setEditedTitle(target.title);
        setEditedSections(target.sections || {});
        return target;
      });
    } else {
      setActiveReview(null);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const selectReview = (rev: LiteratureReview) => {
    setActiveReview(rev);
    setEditedTitle(rev.title);
    setEditedSections(rev.sections || {});
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || selectedIds.length === 0) {
      pushToast('Select at least 1 processed paper.', 'error');
      return;
    }
    setGenerating(true);
    setErrorMsg('');
    try {
      const created = await apiRequest<LiteratureReview>('/api/literature/generate', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          document_ids: selectedIds,
          topic: topic.trim(),
          scope: scope.trim(),
          organization_style: orgStyle,
        }),
      });
      setReviews((prev) => [created, ...prev]);
      selectReview(created);
      pushToast(`11-section ${orgStyle} literature review generated.`, 'success');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Generation failed';
      setErrorMsg(msg);
      pushToast(msg, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const isDirty = Boolean(
    activeReview &&
      (editedTitle !== activeReview.title ||
        SECTIONS.some(({ key }) => (editedSections[key] || '') !== (activeReview.sections?.[key] || ''))),
  );

  const handleSaveEdits = async (): Promise<boolean> => {
    if (!activeReview) return false;
    setSaving(true);
    try {
      const updated = await apiRequest<LiteratureReview>(`/api/literature/${activeReview.id}`, {
        method: 'PUT',
        body: JSON.stringify({ title: editedTitle, sections: editedSections }),
      });
      setReviews((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      selectReview(updated);
      pushToast('Literature review changes saved.', 'success');
      return true;
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to save edits', 'error');
      return false;
    } finally {
      setSaving(false);
    }
  };

  const handleExport = async (format: 'docx' | 'pdf') => {
    if (!activeReview) return;
    if (isDirty) {
      const ok = await handleSaveEdits();
      if (!ok) return;
    }
    try {
      await downloadBlob(
        `/api/literature/${activeReview.id}/export?format=${format}`,
        `literature_review_${activeReview.id.slice(0, 8)}.${format}`,
      );
    } catch (err) {
      pushToast(err instanceof Error ? err.message : `Failed to export ${format.toUpperCase()}`, 'error');
    }
  };

  const handleRegenSection = async (sectionKey: string) => {
    if (!activeReview) return;
    setRegenKey(sectionKey);
    try {
      const updated = await apiRequest<LiteratureReview>(
        `/api/literature/${activeReview.id}/regenerate-section`,
        {
          method: 'POST',
          body: JSON.stringify({ section: sectionKey }),
        },
      );
      setReviews((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      selectReview(updated);
      pushToast(`Regenerated ${sectionKey.replace('_', ' ')} section.`, 'success');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Regeneration failed', 'error');
    } finally {
      setRegenKey(null);
    }
  };

  const handleDeleteReview = async (id: string) => {
    try {
      await apiRequest(`/api/literature/${id}`, { method: 'DELETE' });
      const remaining = reviews.filter((r) => r.id !== id);
      setReviews(remaining);
      if (activeReview?.id === id) {
        if (remaining[0]) selectReview(remaining[0]);
        else setActiveReview(null);
      }
      pushToast('Literature review deleted.', 'info');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete review', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="EDITORIAL SYNTHESIS STUDIO"
        title="Literature Review Generator"
        subtitle="Draft cohesive thematic or chronological 11-section academic reviews with inline page citations, live editing, and DOCX/PDF export."
        actions={
          activeReview && (
            <>
              <Button variant="secondary" size="sm" loading={saving} onClick={() => void handleSaveEdits()}>
                <Save className="h-4 w-4" aria-hidden="true" />
                {isDirty ? 'Save Edits*' : 'Save Edits'}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => void handleExport('docx')}>
                <Download className="h-4 w-4" aria-hidden="true" />
                Export DOCX
              </Button>
              <Button size="sm" onClick={() => void handleExport('pdf')}>
                <Download className="h-4 w-4" aria-hidden="true" />
                Export PDF
              </Button>
            </>
          )
        }
      />

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-4 py-3 text-xs font-medium text-[#B4236C]">
          {errorMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-8">
          <form onSubmit={handleGenerate} className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-[#28243A]">Configure Literature Review</h2>
              <div className="inline-flex rounded-xl border border-[#E9E2F3] bg-[#FAF8FF] p-0.5 text-xs">
                {(['thematic', 'chronological'] as const).map((style) => (
                  <button
                    key={style}
                    type="button"
                    onClick={() => setOrgStyle(style)}
                    className={`rounded-lg px-3 py-1 font-semibold capitalize transition-colors ${
                      orgStyle === style
                        ? 'bg-[#FFFFFF] text-[#7047D7] shadow-xs'
                        : 'text-[#817B91]'
                    }`}
                  >
                    {style}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label htmlFor="lit-topic" className="block text-xs font-medium text-[#28243A] mb-1">
                  Research Topic
                </label>
                <input
                  id="lit-topic"
                  type="text"
                  required
                  minLength={3}
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g., Retrieval-Augmented Scientific Synthesis"
                  className="w-full rounded-xl border border-[#E9E2F3] px-3 py-2 text-sm text-[#28243A]"
                />
              </div>
              <div>
                <label htmlFor="lit-scope" className="block text-xs font-medium text-[#28243A] mb-1">
                  Review Scope
                </label>
                <input
                  id="lit-scope"
                  type="text"
                  required
                  minLength={5}
                  value={scope}
                  onChange={(e) => setScope(e.target.value)}
                  placeholder="e.g., Compare methodologies, benchmarks, and gaps (2022–2026)"
                  className="w-full rounded-xl border border-[#E9E2F3] px-3 py-2 text-sm text-[#28243A]"
                />
              </div>
            </div>

            <div>
              <p className="text-xs font-medium text-[#28243A] mb-2">
                Source Papers ({selectedIds.length} selected)
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-36 overflow-y-auto">
                {docs.map((d) => (
                  <label
                    key={d.id}
                    className={`flex items-start gap-2 rounded-xl border p-2 text-xs cursor-pointer ${
                      selectedIds.includes(d.id)
                        ? 'border-[#7047D7] bg-[#F4EEFF]/60'
                        : 'border-[#E9E2F3]'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(d.id)}
                      onChange={() =>
                        setSelectedIds((prev) =>
                          prev.includes(d.id) ? prev.filter((x) => x !== d.id) : [...prev, d.id],
                        )
                      }
                      className="mt-0.5 accent-[#7047D7]"
                    />
                    <span className="truncate font-medium text-[#28243A]">
                      {d.doc_metadata?.title || d.filename}
                    </span>
                  </label>
                ))}
              </div>
            </div>

            <Button type="submit" loading={generating} disabled={docs.length === 0}>
              <BookOpen className="h-4 w-4" aria-hidden="true" />
              Generate 11-Section Review
            </Button>
          </form>
        </Card>

        <Card className="lg:col-span-4 bg-[#FAF8FF]">
          <h2 className="text-sm font-semibold text-[#28243A] mb-3">Saved Reviews</h2>
          {reviews.length === 0 ? (
            <p className="text-xs text-[#817B91]">No literature reviews generated yet.</p>
          ) : (
            <ul className="space-y-2 max-h-60 overflow-y-auto">
              {reviews.map((rev) => (
                <li key={rev.id} className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => selectReview(rev)}
                    className={`flex-1 min-w-0 text-left rounded-xl border p-2.5 text-xs ${
                      activeReview?.id === rev.id
                        ? 'border-[#7047D7] bg-[#FFFFFF] text-[#7047D7] font-semibold shadow-xs'
                        : 'border-[#E9E2F3] bg-[#FFFFFF]/60 hover:bg-[#FFFFFF] text-[#28243A]'
                    }`}
                  >
                    <p className="truncate">{rev.title}</p>
                    <p className="font-mono-tech text-[10px] text-[#817B91] mt-0.5">
                      {rev.document_ids.length} papers · {new Date(rev.updated_at).toLocaleDateString()}
                    </p>
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete ${rev.title}`}
                    onClick={() => void handleDeleteReview(rev.id)}
                    className="p-2 rounded-lg text-[#817B91] hover:text-[#B4236C] hover:bg-[#FFF0F7]"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Studio Editor with Section Outline Rail */}
      {!activeReview ? (
        <EmptyState
          icon={<BookOpen className="h-6 w-6" />}
          title="No literature review selected"
          description="Specify your research topic and scope above to synthesize a structured 11-section academic literature review."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <aside className="hidden lg:block lg:col-span-3 lg:sticky lg:top-20">
            <Card className="bg-[#FAF8FF] p-4">
              <span className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                Manuscript Outline
              </span>
              <ul className="mt-3 space-y-1 text-xs">
                {SECTIONS.map(({ key, label }) => (
                  <li key={key}>
                    <a
                      href={`#lit-sec-${key}`}
                      className="block rounded-lg px-2.5 py-1.5 text-[#28243A]/85 hover:bg-[#FFFFFF] hover:text-[#7047D7] transition-colors"
                    >
                      {label}
                    </a>
                  </li>
                ))}
              </ul>
            </Card>
          </aside>

          <div className="lg:col-span-9 space-y-4">
            <Card className="pw-aurora-light">
              <label htmlFor="rev-title-edit" className="font-mono-tech block text-[10px] font-semibold uppercase tracking-[0.14em] text-[#7047D7] mb-1.5">
                Manuscript Title
              </label>
              <input
                id="rev-title-edit"
                type="text"
                value={editedTitle}
                onChange={(e) => setEditedTitle(e.target.value)}
                className="font-editorial w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-4 py-2.5 text-xl font-semibold text-[#28243A]"
              />
              <div className="mt-3 flex flex-wrap gap-2 text-xs">
                {activeReview.citations_used.map((cit) => (
                  <Badge key={cit.document_id} tone="purple">
                    {cit.paper_title}
                    {cit.pages_referenced.length > 0 ? ` (pp. ${cit.pages_referenced.join(', ')})` : ''}
                  </Badge>
                ))}
              </div>
              {activeReview.unsupported_claims.length > 0 && (
                <div className="mt-3 rounded-xl border border-[#F5C2DE] bg-[#FFF0F7] p-3 text-xs">
                  <p className="font-semibold text-[#B4236C]">Evidence Boundary Notes (Unsupported in Corpus):</p>
                  <ul className="mt-1 list-disc list-inside text-[#28243A]">
                    {activeReview.unsupported_claims.map((u, idx) => <li key={idx}>{u}</li>)}
                  </ul>
                </div>
              )}
            </Card>

            {SECTIONS.map(({ key, label }) => (
              <Card key={key}>
                <div id={`lit-sec-${key}`} className="flex items-center justify-between gap-2 mb-2.5">
                  <label htmlFor={`sec-${key}`} className="font-editorial text-lg font-semibold text-[#28243A]">
                    {label}
                  </label>
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={regenKey === key}
                    onClick={() => void handleRegenSection(key)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Regenerate
                  </Button>
                </div>
                <textarea
                  id={`sec-${key}`}
                  rows={5}
                  value={editedSections[key] || ''}
                  onChange={(e) =>
                    setEditedSections((prev) => ({ ...prev, [key]: e.target.value }))
                  }
                  className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] p-3.5 text-sm leading-relaxed text-[#28243A]"
                />
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
