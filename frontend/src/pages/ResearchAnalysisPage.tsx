import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BookMarked, Download, RefreshCw, Sparkles } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { DocumentItem, ResearchAnalysis } from '../types';
import { Badge, Button, Card, EmptyState, PageHeader } from '../components/ui/DesignSystem';

type SectionKey = 'paper_info' | 'research_objectives' | 'methodology' | 'research_findings';

export const ResearchAnalysisPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const docParam = searchParams.get('doc') || '';
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>(docParam);
  const [analysis, setAnalysis] = useState<ResearchAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [regenSection, setRegenSection] = useState<SectionKey | null>(null);
  const [errorMsg, setErrorMsg] = useState('');

  const loadDocs = useCallback(async () => {
    if (!activeWorkspace) return;
    const list = await apiRequest<DocumentItem[]>(
      `/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`,
    );
    const completed = list.filter((d) => d.processing_status === 'completed');
    setDocs(completed);
    setSelectedDocId((curr) => {
      if (docParam && completed.some((d) => d.id === docParam)) return docParam;
      if (curr && completed.some((d) => d.id === curr)) return curr;
      return completed[0]?.id || '';
    });
  }, [activeWorkspace, docParam]);

  useEffect(() => {
    void loadDocs();
  }, [loadDocs]);

  const loadAnalysis = useCallback(async (docId: string) => {
    if (!docId) {
      setAnalysis(null);
      return;
    }
    setLoading(true);
    try {
      const res = await apiRequest<ResearchAnalysis>(`/api/research/${docId}`);
      setAnalysis(res);
    } catch {
      setAnalysis(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedDocId) {
      void loadAnalysis(selectedDocId);
    }
  }, [selectedDocId, loadAnalysis]);

  const handleAnalyze = async (forceRefresh = false) => {
    if (!selectedDocId) return;
    setAnalyzing(true);
    setErrorMsg('');
    try {
      const res = await apiRequest<ResearchAnalysis>('/api/research/analyze', {
        method: 'POST',
        body: JSON.stringify({ document_id: selectedDocId, force_refresh: forceRefresh }),
      });
      setAnalysis(res);
      pushToast('Structured LLM research extraction complete.', 'success');
      await loadDocs();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Research analysis failed';
      setErrorMsg(msg);
      pushToast(msg, 'error');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleRegenerateSection = async (section: SectionKey) => {
    if (!selectedDocId) return;
    setRegenSection(section);
    try {
      const res = await apiRequest<ResearchAnalysis>(
        `/api/research/${selectedDocId}/regenerate-section`,
        {
          method: 'POST',
          body: JSON.stringify({ section }),
        },
      );
      setAnalysis(res);
      pushToast(`Regenerated ${section.replace('_', ' ')} section.`, 'success');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Section regeneration failed', 'error');
    } finally {
      setRegenSection(null);
    }
  };

  const handleExportJson = () => {
    if (!analysis) return;
    const blob = new Blob([JSON.stringify(analysis, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `paperwise_analysis_${analysis.document_id.slice(0, 8)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="DOCUMENT INTELLIGENCE"
        title="Research Analysis"
        subtitle="Structured LLM extraction of objectives, algorithms, datasets, metrics, experimental results, limitations, and verbatim page citations."
        actions={
          docs.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Select paper for research analysis"
                value={selectedDocId}
                onChange={(e) => {
                  setSelectedDocId(e.target.value);
                  setSearchParams({ doc: e.target.value });
                }}
                className="max-w-xs rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#28243A]"
              >
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.doc_metadata?.title || d.filename}
                  </option>
                ))}
              </select>
              {analysis && (
                <Button variant="secondary" size="sm" onClick={handleExportJson}>
                  <Download className="h-4 w-4" aria-hidden="true" />
                  Export JSON
                </Button>
              )}
              <Button onClick={() => void handleAnalyze(Boolean(analysis))} loading={analyzing}>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                {analysis ? 'Re-Analyze Full Paper' : 'Run LLM Analysis'}
              </Button>
            </div>
          )
        }
      />

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-4 py-3 text-xs font-medium text-[#B4236C]">
          {errorMsg}
        </div>
      )}

      {docs.length === 0 ? (
        <EmptyState
          icon={<Sparkles className="h-6 w-6" />}
          title="No processed papers available"
          description="Upload and process at least one PDF in My Papers before running structured LLM analysis."
        />
      ) : loading ? (
        <Card className="py-12 text-center text-sm text-[#817B91]">Loading paper analysis...</Card>
      ) : !analysis ? (
        <EmptyState
          icon={<Sparkles className="h-6 w-6" />}
          title="Ready to extract structured research intelligence"
          description="Click 'Run LLM Analysis' above to extract paper metadata, problem statements, algorithms, datasets, metrics, findings, limitations, and page-level source citations."
          action={
            <Button onClick={() => void handleAnalyze(false)} loading={analyzing}>
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Run LLM Analysis
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Main Structured Intelligence Column */}
          <div className="lg:col-span-8 space-y-5">
            {/* 1. Paper Info */}
            <Card className="pw-aurora-light">
              <div className="flex items-start justify-between gap-4 pb-3 border-b border-[#E9E2F3]">
                <div>
                  <span className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                    01 · Paper Metadata
                  </span>
                  <h2 className="font-editorial mt-1 text-2xl font-semibold text-[#28243A]">
                    {analysis.paper_info.title}
                  </h2>
                  <p className="mt-1 text-xs text-[#817B91]">
                    {analysis.paper_info.authors.join(', ') || 'Authors not specified'}
                    {analysis.paper_info.publication_year ? ` · ${analysis.paper_info.publication_year}` : ''}
                    {analysis.paper_info.research_domain ? ` · ${analysis.paper_info.research_domain}` : ''}
                  </p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={regenSection === 'paper_info'}
                  onClick={() => void handleRegenerateSection('paper_info')}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Regenerate
                </Button>
              </div>
              <p className="mt-4 text-sm text-[#28243A] leading-relaxed">
                {analysis.paper_info.abstract || 'No abstract extracted.'}
              </p>
              {analysis.paper_info.keywords.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {analysis.paper_info.keywords.map((kw) => (
                    <Badge key={kw} tone="purple">{kw}</Badge>
                  ))}
                </div>
              )}
            </Card>

            {/* 2. Research Objectives */}
            <Card>
              <div className="flex items-center justify-between gap-4 pb-3 border-b border-[#E9E2F3]">
                <span className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                  02 · Research Objectives &amp; Motivation
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={regenSection === 'research_objectives'}
                  onClick={() => void handleRegenerateSection('research_objectives')}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Regenerate
                </Button>
              </div>
              <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                <div className="rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#7047D7]">
                    Research Problem
                  </h3>
                  <p className="mt-1.5 text-[#28243A]">{analysis.research_objectives.research_problem}</p>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#7047D7]">
                    Problem Statement
                  </h3>
                  <p className="mt-1.5 text-[#28243A]">{analysis.research_objectives.problem_statement}</p>
                </div>
              </div>
              <div className="mt-4 text-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91]">
                  Motivation
                </h3>
                <p className="mt-1 text-[#28243A]">{analysis.research_objectives.research_motivation}</p>
              </div>
              {analysis.research_objectives.research_objectives.length > 0 && (
                <div className="mt-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91]">
                    Key Objectives
                  </h3>
                  <ul className="mt-2 list-disc list-inside space-y-1 text-sm text-[#28243A]">
                    {analysis.research_objectives.research_objectives.map((obj, idx) => (
                      <li key={idx}>{obj}</li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>

            {/* 3. Methodology */}
            <Card>
              <div className="flex items-center justify-between gap-4 pb-3 border-b border-[#E9E2F3]">
                <span className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                  03 · Methodology &amp; Experimental Setup
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={regenSection === 'methodology'}
                  onClick={() => void handleRegenerateSection('methodology')}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Regenerate
                </Button>
              </div>
              <p className="mt-4 text-sm text-[#28243A] leading-relaxed">
                {analysis.methodology.methodology}
              </p>
              <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[
                  { label: 'Algorithms', items: analysis.methodology.algorithms },
                  { label: 'Models', items: analysis.methodology.models },
                  { label: 'Datasets', items: analysis.methodology.datasets },
                  { label: 'Evaluation Metrics', items: analysis.methodology.evaluation_metrics },
                ].map((group) => (
                  <div key={group.label} className="rounded-xl border border-[#E9E2F3] bg-[#FAF8FF] p-3.5">
                    <h3 className="text-xs font-semibold text-[#7047D7]">{group.label}</h3>
                    {group.items.length === 0 ? (
                      <p className="mt-1.5 text-xs text-[#817B91]">Not reported</p>
                    ) : (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {group.items.map((val, i) => (
                          <Badge key={i} tone="neutral">{val}</Badge>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
              <div className="mt-4 rounded-xl border border-[#E9E2F3] p-4 text-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91]">
                  Experimental Setup
                </h3>
                <p className="mt-1 text-[#28243A]">{analysis.methodology.experimental_setup}</p>
              </div>
            </Card>

            {/* 4. Research Findings */}
            <Card>
              <div className="flex items-center justify-between gap-4 pb-3 border-b border-[#E9E2F3]">
                <span className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.16em] text-[#B4236C]">
                  04 · Findings, Strengths, Limitations &amp; Future Scope
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={regenSection === 'research_findings'}
                  onClick={() => void handleRegenerateSection('research_findings')}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Regenerate
                </Button>
              </div>
              <div className="mt-4 rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-4 text-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#7047D7]">
                  Experimental Results Summary
                </h3>
                <p className="mt-1.5 text-[#28243A]">{analysis.research_findings.experimental_results}</p>
              </div>
              <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91] mb-2">
                    Main Findings
                  </h3>
                  <ul className="list-disc list-inside space-y-1 text-[#28243A]">
                    {analysis.research_findings.main_findings.map((f, i) => <li key={i}>{f}</li>)}
                  </ul>
                </div>
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91] mb-2">
                    Important Observations
                  </h3>
                  <ul className="list-disc list-inside space-y-1 text-[#28243A]">
                    {analysis.research_findings.important_observations.map((o, i) => <li key={i}>{o}</li>)}
                  </ul>
                </div>
                <div className="rounded-xl border border-[#E9E2F3] p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#067647] mb-2">
                    Strengths
                  </h3>
                  <ul className="list-disc list-inside space-y-1 text-[#28243A]">
                    {analysis.research_findings.strengths.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
                <div className="rounded-xl border border-[#F5C2DE] bg-[#FFF0F7]/50 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#B4236C] mb-2">
                    Limitations
                  </h3>
                  <ul className="list-disc list-inside space-y-1 text-[#28243A]">
                    {analysis.research_findings.limitations.map((l, i) => <li key={i}>{l}</li>)}
                  </ul>
                </div>
              </div>
              {analysis.research_findings.future_scope.length > 0 && (
                <div className="mt-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#817B91] mb-1.5">
                    Future Scope
                  </h3>
                  <ul className="list-disc list-inside space-y-1 text-sm text-[#28243A]">
                    {analysis.research_findings.future_scope.map((fs, i) => <li key={i}>{fs}</li>)}
                  </ul>
                </div>
              )}
            </Card>
          </div>

          {/* Sticky Source Citations Rail */}
          <aside className="lg:col-span-4 lg:sticky lg:top-20 space-y-4">
            <Card className="bg-[#FAF8FF]">
              <div className="flex items-center justify-between gap-2 mb-3">
                <span className="flex items-center gap-2 text-sm font-semibold text-[#28243A]">
                  <BookMarked className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
                  Evidence Rail
                </span>
                <Badge tone="neutral">{analysis.source_citations.length} citations</Badge>
              </div>
              <p className="font-mono-tech text-[10px] text-[#817B91] mb-3">
                Model: {analysis.model_used}
              </p>

              {analysis.source_citations.length === 0 ? (
                <p className="text-xs text-[#817B91]">No explicit page citations extracted.</p>
              ) : (
                <div className="space-y-2.5 max-h-[65vh] overflow-y-auto pr-1">
                  {analysis.source_citations.map((cit, idx) => (
                    <div key={idx} className="rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] p-3 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold text-[#7047D7] leading-snug">{cit.claim}</span>
                        <Badge tone="purple" className="shrink-0">
                          {cit.page_number ? `p. ${cit.page_number}` : cit.section}
                        </Badge>
                      </div>
                      {cit.quote && (
                        <blockquote className="mt-2 border-l-2 border-[#E88ABF] pl-2.5 italic text-[#817B91]">
                          &ldquo;{cit.quote}&rdquo;
                        </blockquote>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </aside>
        </div>
      )}
    </div>
  );
};
