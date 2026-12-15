import React, { useCallback, useEffect, useState } from 'react';
import { Download, GitCompare, Trash2 } from 'lucide-react';
import { apiRequest, downloadBlob } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { DocumentItem, PaperComparison } from '../types';
import { ComparisonCharts } from '../components/charts/ComparisonCharts';
import { Badge, Button, Card, EmptyState, PageHeader } from '../components/ui/DesignSystem';

export const PaperComparisonPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [customTitle, setCustomTitle] = useState('');
  const [comparisons, setComparisons] = useState<PaperComparison[]>([]);
  const [activeComp, setActiveComp] = useState<PaperComparison | null>(null);
  const [running, setRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const loadData = useCallback(async () => {
    if (!activeWorkspace) return;
    const [docList, compList] = await Promise.all([
      apiRequest<DocumentItem[]>(`/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
      apiRequest<PaperComparison[]>(`/api/comparison?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
    ]);
    const completed = docList.filter((d) => d.processing_status === 'completed');
    setDocs(completed);
    setComparisons(compList);
    setActiveComp((curr) => {
      if (curr && compList.some((c) => c.id === curr.id)) return curr;
      return compList[0] || null;
    });
  }, [activeWorkspace]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const toggleDoc = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleCreateComparison = async () => {
    if (!activeWorkspace || selectedIds.length < 2) {
      pushToast('Select at least 2 processed papers to compare.', 'error');
      return;
    }
    setRunning(true);
    setErrorMsg('');
    try {
      const created = await apiRequest<PaperComparison>('/api/comparison/create', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspace.id,
          document_ids: selectedIds,
          title: customTitle.trim() || undefined,
        }),
      });
      setComparisons((prev) => [created, ...prev]);
      setActiveComp(created);
      setCustomTitle('');
      pushToast('Multi-paper comparison synthesized.', 'success');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Comparison failed';
      setErrorMsg(msg);
      pushToast(msg, 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleDeleteComparison = async (id: string) => {
    try {
      await apiRequest(`/api/comparison/${id}`, { method: 'DELETE' });
      const remaining = comparisons.filter((c) => c.id !== id);
      setComparisons(remaining);
      if (activeComp?.id === id) setActiveComp(remaining[0] || null);
      pushToast('Comparison removed.', 'info');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete comparison', 'error');
    }
  };

  const paperKeys = activeComp?.comparison_data.comparison_table?.length
    ? Array.from(
        new Set(
          activeComp.comparison_data.comparison_table.flatMap((r) =>
            Object.keys(r.values_by_paper || {}),
          ),
        ),
      )
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CROSS-PAPER SYNTHESIS"
        title="Paper Comparison Studio"
        subtitle="Synthesize methodologies, datasets, experimental setups, conflicting findings, and verifiable numeric metrics across papers."
        actions={
          activeComp && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() =>
                void downloadBlob(
                  `/api/comparison/${activeComp.id}/export?format=markdown`,
                  `paperwise_comparison_${activeComp.id.slice(0, 8)}.md`,
                )
              }
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              Export Report (.md)
            </Button>
          )
        }
      />

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-4 py-3 text-xs font-medium text-[#B4236C]">
          {errorMsg}
        </div>
      )}

      {/* Synthesis Launcher & Saved Runs */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-8">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-[#28243A]">
              Select 2 or More Processed Papers
            </h2>
            <span className="font-mono-tech text-[11px] text-[#7047D7]">
              {selectedIds.length} selected
            </span>
          </div>
          {docs.length < 2 ? (
            <p className="text-sm text-[#817B91]">
              Upload and process at least 2 papers in My Papers to run multi-paper synthesis.
            </p>
          ) : (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-52 overflow-y-auto pr-1">
                {docs.map((doc) => {
                  const checked = selectedIds.includes(doc.id);
                  return (
                    <label
                      key={doc.id}
                      className={`flex items-start gap-2.5 rounded-xl border p-3 text-xs cursor-pointer transition-colors ${
                        checked
                          ? 'border-[#7047D7] bg-[#F4EEFF]/70'
                          : 'border-[#E9E2F3] bg-[#FFFFFF] hover:bg-[#FAF8FF]'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleDoc(doc.id)}
                        className="mt-0.5 accent-[#7047D7]"
                      />
                      <span className="font-medium text-[#28243A] line-clamp-2">
                        {doc.doc_metadata?.title || doc.filename}
                      </span>
                    </label>
                  );
                })}
              </div>
              <div className="mt-4 flex flex-col sm:flex-row gap-3">
                <input
                  type="text"
                  aria-label="Optional comparison title"
                  value={customTitle}
                  onChange={(e) => setCustomTitle(e.target.value)}
                  placeholder="Optional title (e.g., Retrieval Architectures Benchmark)"
                  className="flex-1 rounded-xl border border-[#E9E2F3] px-3.5 py-2 text-sm text-[#28243A]"
                />
                <Button onClick={() => void handleCreateComparison()} loading={running} disabled={selectedIds.length < 2}>
                  <GitCompare className="h-4 w-4" aria-hidden="true" />
                  Synthesize Comparison
                </Button>
              </div>
            </>
          )}
        </Card>

        <Card className="lg:col-span-4 bg-[#FAF8FF]">
          <h2 className="text-sm font-semibold text-[#28243A] mb-3">Saved Comparisons</h2>
          {comparisons.length === 0 ? (
            <p className="text-xs text-[#817B91]">No comparisons generated yet.</p>
          ) : (
            <ul className="space-y-2 max-h-56 overflow-y-auto">
              {comparisons.map((c) => (
                <li key={c.id} className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setActiveComp(c)}
                    className={`flex-1 min-w-0 text-left rounded-xl border p-2.5 text-xs transition-colors ${
                      activeComp?.id === c.id
                        ? 'border-[#7047D7] bg-[#FFFFFF] text-[#7047D7] font-semibold shadow-xs'
                        : 'border-[#E9E2F3] bg-[#FFFFFF]/60 hover:bg-[#FFFFFF] text-[#28243A]'
                    }`}
                  >
                    <p className="truncate">{c.title}</p>
                    <p className="font-mono-tech text-[10px] text-[#817B91] mt-0.5">
                      {c.document_ids.length} papers · {new Date(c.created_at).toLocaleDateString()}
                    </p>
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete ${c.title}`}
                    onClick={() => void handleDeleteComparison(c.id)}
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

      {/* Active Synthesis View */}
      {!activeComp ? (
        <EmptyState
          icon={<GitCompare className="h-6 w-6" />}
          title="No comparison selected"
          description="Select 2 or more papers above and click Synthesize Comparison to generate an LLM-powered comparative matrix."
        />
      ) : (
        <div className="space-y-6">
          <Card className="pw-aurora-light">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <Badge tone="purple">Overall Comparative Synthesis</Badge>
              <span className="font-mono-tech text-[11px] text-[#817B91]">Model: {activeComp.model_used}</span>
            </div>
            <h2 className="font-editorial text-2xl font-semibold text-[#28243A]">{activeComp.title}</h2>
            <p className="mt-2.5 text-sm text-[#28243A] leading-relaxed">
              {activeComp.comparison_data.overall_comparative_synthesis}
            </p>
          </Card>

          <ComparisonCharts seriesList={activeComp.comparison_data.numeric_metrics || []} />

          {activeComp.comparison_data.comparison_table.length > 0 && (
            <Card className="overflow-hidden p-0">
              <div className="px-5 py-4 border-b border-[#E9E2F3] bg-[#FAF8FF]">
                <h2 className="text-base font-semibold text-[#28243A]">Interactive Comparison Matrix</h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <caption className="visually-hidden">Cross-paper methodological and experimental comparison</caption>
                  <thead>
                    <tr className="border-b border-[#E9E2F3] bg-[#FAF8FF]/60 text-[#817B91]">
                      <th scope="col" className="px-4 py-3 font-semibold min-w-[160px]">Dimension</th>
                      {paperKeys.map((pk) => (
                        <th scope="col" key={pk} className="px-4 py-3 font-semibold min-w-[200px] text-[#28243A]">
                          {pk}
                        </th>
                      ))}
                      <th scope="col" className="px-4 py-3 font-semibold min-w-[220px] text-[#7047D7]">
                        Synthesis Note
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E9E2F3]">
                    {activeComp.comparison_data.comparison_table.map((row, idx) => (
                      <tr key={idx} className="align-top hover:bg-[#FAF8FF]/50">
                        <th scope="row" className="px-4 py-3 font-semibold text-[#28243A]">
                          {row.dimension}
                        </th>
                        {paperKeys.map((pk) => (
                          <td key={pk} className="px-4 py-3 text-[#28243A]/90 leading-relaxed">
                            {row.values_by_paper?.[pk] || '—'}
                          </td>
                        ))}
                        <td className="px-4 py-3 text-[#7047D7] bg-[#F4EEFF]/25 leading-relaxed">
                          {row.synthesis_note || '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <Card>
              <h2 className="text-sm font-semibold text-[#28243A] mb-3">Common Methodologies</h2>
              <ul className="list-disc list-inside space-y-1.5 text-sm text-[#28243A]">
                {activeComp.comparison_data.common_methodologies.map((m, i) => <li key={i}>{m}</li>)}
              </ul>
              <h3 className="mt-5 text-sm font-semibold text-[#28243A] mb-2">Experimental &amp; Dataset Differences</h3>
              <ul className="list-disc list-inside space-y-1.5 text-sm text-[#817B91]">
                {activeComp.comparison_data.experimental_differences.map((d, i) => <li key={i}>{d}</li>)}
                {activeComp.comparison_data.dataset_comparisons.map((dc, i) => <li key={`dc-${i}`}>{dc}</li>)}
              </ul>
            </Card>

            <Card>
              <h2 className="text-sm font-semibold text-[#28243A] mb-3">Conflicting Findings &amp; Results Synthesis</h2>
              <p className="text-sm text-[#28243A] mb-4">{activeComp.comparison_data.results_comparison}</p>
              {activeComp.comparison_data.conflicting_findings.length > 0 ? (
                <div className="space-y-2.5">
                  {activeComp.comparison_data.conflicting_findings.map((cf, i) => (
                    <div key={i} className="rounded-xl border border-[#F5C2DE] bg-[#FFF0F7]/60 p-3 text-xs">
                      <p className="font-semibold text-[#B4236C]">{cf.topic}</p>
                      <p className="mt-1 text-[#28243A]">{cf.description}</p>
                      {cf.evidence && <p className="mt-1 text-[#817B91]">Evidence: {cf.evidence}</p>}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[#817B91]">No direct conflicting findings identified.</p>
              )}
            </Card>
          </div>

          {activeComp.comparison_data.side_by_side_profiles.length > 0 && (
            <div className="space-y-3">
              <h2 className="text-base font-semibold text-[#28243A]">Side-by-Side Paper Profiles</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {activeComp.comparison_data.side_by_side_profiles.map((prof) => (
                  <Card key={prof.document_id}>
                    <h3 className="font-editorial text-lg font-semibold text-[#7047D7]">{prof.paper_title}</h3>
                    <dl className="mt-3 space-y-2 text-xs">
                      <div><dt className="font-semibold text-[#28243A]">Objective:</dt><dd className="text-[#817B91]">{prof.research_objective}</dd></div>
                      <div><dt className="font-semibold text-[#28243A]">Methodology:</dt><dd className="text-[#817B91]">{prof.methodology}</dd></div>
                      <div><dt className="font-semibold text-[#28243A]">Datasets:</dt><dd className="text-[#817B91]">{prof.datasets.join(', ') || '—'}</dd></div>
                      <div><dt className="font-semibold text-[#28243A]">Reported Results:</dt><dd className="text-[#28243A]">{prof.reported_results}</dd></div>
                      <div><dt className="font-semibold text-[#067647]">Strengths:</dt><dd className="text-[#817B91]">{prof.strengths.join('; ')}</dd></div>
                      <div><dt className="font-semibold text-[#B4236C]">Limitations:</dt><dd className="text-[#817B91]">{prof.limitations.join('; ')}</dd></div>
                    </dl>
                  </Card>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
