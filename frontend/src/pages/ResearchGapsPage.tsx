import React, { useCallback, useEffect, useState } from 'react';
import { Compass, Lightbulb, Quote, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { DocumentItem, ResearchGap } from '../types';
import { Badge, Button, Card, EmptyState, PageHeader } from '../components/ui/DesignSystem';

export const ResearchGapsPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [focusArea, setFocusArea] = useState('');
  const [gaps, setGaps] = useState<ResearchGap[]>([]);
  const [filterType, setFilterType] = useState<string>('all');
  const [discovering, setDiscovering] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    const [docList, gapList] = await Promise.all([
      apiRequest<DocumentItem[]>(`/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
      apiRequest<ResearchGap[]>(`/api/gaps?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
    ]);
    const completed = docList.filter((d) => d.processing_status === 'completed');
    setDocs(completed);
    setSelectedIds(completed.map((d) => d.id));
    setGaps(gapList);
  }, [activeWorkspace]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const toggleDoc = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleDiscover = async () => {
    if (!activeWorkspace || selectedIds.length === 0) {
      pushToast('Select at least 1 processed paper to discover gaps.', 'error');
      return;
    }
    setDiscovering(true);
    setErrorMsg('');
    try {
      const created = await apiRequest<ResearchGap[]>('/api/gaps/discover', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          document_ids: selectedIds,
          focus_area: focusArea.trim() || undefined,
        }),
      });
      setGaps((prev) => [...created, ...prev]);
      pushToast(`Discovered ${created.length} potential research gaps in this collection.`, 'success');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Gap discovery failed';
      setErrorMsg(msg);
      pushToast(msg, 'error');
    } finally {
      setDiscovering(false);
    }
  };

  const handleDeleteGap = async (id: string) => {
    try {
      await apiRequest(`/api/gaps/${id}`, { method: 'DELETE' });
      setGaps((prev) => prev.filter((g) => g.id !== id));
      pushToast('Research gap removed.', 'info');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete gap', 'error');
    }
  };

  const filteredGaps = gaps.filter((g) => filterType === 'all' || g.gap_type === filterType);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="GAP DISCOVERY ENGINE"
        title="Research Gaps & Opportunities"
        subtitle="Surface recurring author limitations and AI-inferred cross-paper opportunities strictly grounded in your analyzed collection."
      />

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-4 py-3 text-xs font-medium text-[#B4236C]">
          {errorMsg}
        </div>
      )}

      <Card className="pw-aurora-light">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold text-[#28243A]">
            Select Papers to Analyze for Research Gaps
          </h2>
          <span className="font-mono-tech text-[11px] text-[#7047D7]">
            {selectedIds.length} / {docs.length} active
          </span>
        </div>
        {docs.length === 0 ? (
          <p className="text-sm text-[#817B91]">Upload and process PDFs in My Papers first.</p>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 max-h-44 overflow-y-auto pr-1">
              {docs.map((d) => (
                <label
                  key={d.id}
                  className={`flex items-start gap-2 rounded-xl border p-2.5 text-xs cursor-pointer transition-colors ${
                    selectedIds.includes(d.id)
                      ? 'border-[#7047D7] bg-[#FFFFFF] shadow-xs'
                      : 'border-[#E9E2F3] bg-[#FFFFFF]/60 hover:bg-[#FFFFFF]'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={selectedIds.includes(d.id)}
                    onChange={() => toggleDoc(d.id)}
                    className="mt-0.5 accent-[#7047D7]"
                  />
                  <span className="font-medium text-[#28243A] line-clamp-2">
                    {d.doc_metadata?.title || d.filename}
                  </span>
                </label>
              ))}
            </div>
            <div className="mt-4 flex flex-col sm:flex-row gap-3">
              <input
                type="text"
                aria-label="Optional focus area"
                value={focusArea}
                onChange={(e) => setFocusArea(e.target.value)}
                placeholder="Optional focus area (e.g., dataset generalization, latency, evaluation metrics)"
                className="flex-1 rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2 text-sm text-[#28243A]"
              />
              <Button onClick={() => void handleDiscover()} loading={discovering} disabled={selectedIds.length === 0}>
                <Compass className="h-4 w-4" aria-hidden="true" />
                Discover Research Gaps ({selectedIds.length})
              </Button>
            </div>
          </>
        )}
      </Card>

      {gaps.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: 'all', label: `All Gaps (${gaps.length})` },
              {
                id: 'explicit_limitation',
                label: `Explicit Limitations (${gaps.filter((g) => g.gap_type === 'explicit_limitation').length})`,
              },
              {
                id: 'ai_inferred_opportunity',
                label: `AI-Inferred Opportunities (${gaps.filter((g) => g.gap_type === 'ai_inferred_opportunity').length})`,
              },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilterType(tab.id)}
                className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold border transition-colors ${
                  filterType === tab.id
                    ? 'bg-[#F4EEFF] border-[#7047D7] text-[#7047D7]'
                    : 'bg-[#FFFFFF] border-[#E9E2F3] text-[#817B91] hover:text-[#28243A]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <p className="text-xs text-[#817B91]">
            Collection-scoped analysis — reflects opportunities within your uploaded papers.
          </p>
        </div>
      )}

      {filteredGaps.length === 0 ? (
        <EmptyState
          icon={<Compass className="h-6 w-6" />}
          title="No research gaps discovered yet"
          description="Run the Gap Discovery Engine above to surface author-reported limitations and AI-inferred opportunities backed by verbatim paper evidence."
        />
      ) : (
        <div className="space-y-4">
          {filteredGaps.map((gap) => {
            const isExplicit = gap.gap_type === 'explicit_limitation';
            return (
              <Card
                key={gap.id}
                className={`border-l-4 ${
                  isExplicit ? 'border-l-[#E88ABF]' : 'border-l-[#7047D7]'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <Badge tone={isExplicit ? 'pink' : 'purple'}>
                    {isExplicit ? 'Explicit Author Limitation' : 'AI-Inferred Research Opportunity'}
                  </Badge>
                  <div className="flex items-center gap-2">
                    <span className="font-mono-tech text-[11px] text-[#817B91]">{gap.model_used}</span>
                    <button
                      type="button"
                      aria-label={`Delete gap ${gap.gap_title}`}
                      onClick={() => void handleDeleteGap(gap.id)}
                      className="p-1.5 rounded-lg text-[#817B91] hover:text-[#B4236C] hover:bg-[#FFF0F7]"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>

                <h2 className="font-editorial text-xl font-semibold text-[#28243A]">{gap.gap_title}</h2>
                <p className="mt-2 text-sm text-[#28243A] leading-relaxed">{gap.detailed_explanation}</p>

                <div className="mt-4 rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-3.5 text-sm">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#7047D7]">
                    Why This Gap Matters
                  </h3>
                  <p className="mt-1 text-[#28243A]">{gap.why_it_matters}</p>
                </div>

                {gap.evidence.length > 0 && (
                  <div className="mt-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91] mb-2 flex items-center gap-1.5">
                      <Quote className="h-3.5 w-3.5 text-[#E88ABF]" aria-hidden="true" />
                      Supporting Evidence from Analyzed Papers
                    </h3>
                    <div className="space-y-2">
                      {gap.evidence.map((ev, idx) => (
                        <div key={idx} className="rounded-xl border border-[#E9E2F3] p-3 text-xs">
                          <div className="flex items-center justify-between gap-2 font-semibold text-[#28243A]">
                            <span>{ev.paper_title}</span>
                            {ev.page_number && <Badge tone="neutral">Page {ev.page_number}</Badge>}
                          </div>
                          <p className="mt-1 italic text-[#817B91]">&ldquo;{ev.quote}&rdquo;</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-xl border border-[#E9E2F3] p-3.5">
                    <h3 className="font-semibold text-[#28243A] flex items-center gap-1.5 mb-2">
                      <Lightbulb className="h-3.5 w-3.5 text-[#7047D7]" aria-hidden="true" />
                      Potential Research Questions
                    </h3>
                    <ul className="list-disc list-inside space-y-1 text-[#28243A]">
                      {gap.potential_research_questions.map((q, i) => <li key={i}>{q}</li>)}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-[#E9E2F3] p-3.5">
                    <h3 className="font-semibold text-[#28243A] mb-2">Possible Research Directions</h3>
                    <ul className="list-disc list-inside space-y-1 text-[#817B91]">
                      {gap.possible_research_directions.map((d, i) => <li key={i}>{d}</li>)}
                    </ul>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
