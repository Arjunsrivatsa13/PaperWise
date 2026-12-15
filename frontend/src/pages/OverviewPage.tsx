import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  Compass,
  FileCheck2,
  FileText,
  GitCompare,
  MessageSquareText,
  Network,
  Sparkles,
  Upload,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { WorkspaceOverview } from '../types';
import { Badge, Button, Card, EmptyState, PageHeader } from '../components/ui/DesignSystem';

export const OverviewPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [overview, setOverview] = useState<WorkspaceOverview | null>(null);
  const [loading, setLoading] = useState(true);

  const loadOverview = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const data = await apiRequest<WorkspaceOverview>(
        `/api/workspaces/${activeWorkspace.id}/overview`,
      );
      setOverview(data);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to load workspace overview', 'error');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, pushToast]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (!overview || overview.processing_papers === 0) return;
    const timer = window.setInterval(() => {
      void loadOverview();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [overview, loadOverview]);

  if (!activeWorkspace) {
    return (
      <EmptyState
        icon={<FileText className="h-6 w-6" />}
        title="No workspace selected"
        description="Create or select a research workspace from the sidebar."
      />
    );
  }

  const indexPct =
    overview && overview.total_papers > 0
      ? Math.round((overview.processed_papers / overview.total_papers) * 100)
      : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CORPUS COMMAND CENTER"
        title={activeWorkspace.name}
        subtitle={
          activeWorkspace.description ||
          'Overview of uploaded papers, semantic index readiness, synthesized insights, and research activity.'
        }
        actions={
          <>
            <Link to="/app/papers">
              <Button size="sm">
                <Upload className="h-4 w-4" aria-hidden="true" />
                Upload Papers
              </Button>
            </Link>
            <Link to="/app/assistant">
              <Button variant="secondary" size="sm">
                <MessageSquareText className="h-4 w-4" aria-hidden="true" />
                Ask AI Assistant
              </Button>
            </Link>
          </>
        }
      />

      {loading && !overview ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((n) => (
            <Card key={n} className="h-32 animate-pulse bg-[#FAF8FF]">
              <div />
            </Card>
          ))}
        </div>
      ) : overview ? (
        <>
          {/* Asymmetric Top Bento: KPIs + Readiness Hero */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <Card className="lg:col-span-5 pw-aurora-light flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                    Corpus Readiness
                  </span>
                  <Badge tone={indexPct === 100 && overview.total_papers > 0 ? 'success' : 'purple'}>
                    {indexPct}% Indexed
                  </Badge>
                </div>
                <h2 className="font-editorial mt-2 text-2xl font-semibold text-[#28243A]">
                  {overview.processed_papers} of {overview.total_papers} papers vector-indexed
                </h2>
                <p className="mt-1 text-xs text-[#817B91]">
                  {overview.analyzed_papers} deep LLM extractions · {overview.processing_papers} queued/active
                </p>
              </div>
              <div className="mt-5">
                <div className="h-2 w-full rounded-full bg-[#E9E2F3] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#7047D7] to-[#E88ABF] transition-all duration-500"
                    style={{ width: `${indexPct}%` }}
                  />
                </div>
              </div>
            </Card>

            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Card className="flex flex-col justify-between">
                <div className="flex items-center justify-between text-xs font-medium text-[#817B91]">
                  <span>Extracted Profiles</span>
                  <FileCheck2 className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
                </div>
                <p className="font-mono-tech mt-3 text-3xl font-bold text-[#28243A]">
                  {overview.analyzed_papers}
                </p>
                <Link to="/app/analysis" className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-[#7047D7] hover:underline">
                  Inspect analyses <ArrowUpRight className="h-3 w-3" />
                </Link>
              </Card>

              <Card className="flex flex-col justify-between">
                <div className="flex items-center justify-between text-xs font-medium text-[#817B91]">
                  <span>Comparisons &amp; Gaps</span>
                  <Compass className="h-4 w-4 text-[#E88ABF]" aria-hidden="true" />
                </div>
                <p className="font-mono-tech mt-3 text-3xl font-bold text-[#28243A]">
                  {overview.comparisons_count + overview.gaps_count}
                </p>
                <p className="mt-2 text-[11px] text-[#817B91]">
                  {overview.comparisons_count} matrices · {overview.gaps_count} gaps
                </p>
              </Card>

              <Card className="flex flex-col justify-between">
                <div className="flex items-center justify-between text-xs font-medium text-[#817B91]">
                  <span>Reviews &amp; Threads</span>
                  <BookOpen className="h-4 w-4 text-[#8C62E8]" aria-hidden="true" />
                </div>
                <p className="font-mono-tech mt-3 text-3xl font-bold text-[#28243A]">
                  {overview.reviews_count + overview.conversations_count}
                </p>
                <p className="mt-2 text-[11px] text-[#817B91]">
                  {overview.reviews_count} reviews · {overview.conversations_count} chats
                </p>
              </Card>
            </div>
          </div>

          {/* Document Library & Intelligence Actions */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <Card className="lg:col-span-7">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold text-[#28243A]">Recent Corpus Documents</h2>
                <Link to="/app/papers" className="text-xs font-semibold text-[#7047D7] hover:underline">
                  Open Library →
                </Link>
              </div>
              {overview.recent_papers.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[#E9E2F3] bg-[#FAF8FF] p-8 text-center">
                  <p className="text-sm text-[#817B91]">
                    No papers uploaded yet. Upload PDFs to trigger extraction, chunking, and vector indexing.
                  </p>
                  <Link to="/app/papers" className="mt-3 inline-block">
                    <Button size="sm" variant="accent">Upload First PDF</Button>
                  </Link>
                </div>
              ) : (
                <ul className="divide-y divide-[#E9E2F3]">
                  {overview.recent_papers.map((p) => (
                    <li key={p.id} className="py-3 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <Link
                          to={`/app/analysis?doc=${p.id}`}
                          className="block truncate text-sm font-medium text-[#28243A] hover:text-[#7047D7]"
                        >
                          {p.title}
                        </Link>
                        <p className="font-mono-tech text-[11px] text-[#817B91]">
                          {p.filename} · {p.page_count}p
                        </p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <Badge
                          tone={
                            p.processing_status === 'completed'
                              ? 'success'
                              : p.processing_status === 'failed'
                                ? 'danger'
                                : 'purple'
                          }
                        >
                          {p.processing_status}
                        </Badge>
                        {p.has_analysis && <Badge tone="pink">Analyzed</Badge>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <div className="lg:col-span-5 space-y-5">
              <Card className="bg-[#FAF8FF]">
                <div className="flex items-center gap-2 mb-3">
                  <Sparkles className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
                  <h2 className="text-base font-semibold text-[#28243A]">Intelligence Signals</h2>
                </div>
                <ul className="space-y-2.5 text-sm text-[#28243A]">
                  {overview.research_insights.map((insight, idx) => (
                    <li key={idx} className="flex items-start gap-2.5 rounded-xl bg-[#FFFFFF] border border-[#E9E2F3] p-3 text-xs leading-relaxed">
                      <span className="mt-1 h-2 w-2 rounded-full bg-gradient-to-r from-[#7047D7] to-[#E88ABF] shrink-0" />
                      <span>{insight}</span>
                    </li>
                  ))}
                </ul>
              </Card>

              <Card>
                <h2 className="text-base font-semibold text-[#28243A] mb-3">Intelligence Modules</h2>
                <div className="grid grid-cols-2 gap-2.5">
                  <Link
                    to="/app/analysis"
                    className="flex items-center justify-between rounded-xl border border-[#E9E2F3] p-3 text-xs font-medium hover:bg-[#FAF8FF] hover:border-[#7047D7] transition-colors"
                  >
                    <span className="flex items-center gap-2">
                      <Sparkles className="h-3.5 w-3.5 text-[#7047D7]" /> Analyze
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#817B91]" />
                  </Link>
                  <Link
                    to="/app/comparison"
                    className="flex items-center justify-between rounded-xl border border-[#E9E2F3] p-3 text-xs font-medium hover:bg-[#FAF8FF] hover:border-[#7047D7] transition-colors"
                  >
                    <span className="flex items-center gap-2">
                      <GitCompare className="h-3.5 w-3.5 text-[#7047D7]" /> Compare
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#817B91]" />
                  </Link>
                  <Link
                    to="/app/gaps"
                    className="flex items-center justify-between rounded-xl border border-[#E9E2F3] p-3 text-xs font-medium hover:bg-[#FAF8FF] hover:border-[#E88ABF] transition-colors"
                  >
                    <span className="flex items-center gap-2">
                      <Compass className="h-3.5 w-3.5 text-[#E88ABF]" /> Find Gaps
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#817B91]" />
                  </Link>
                  <Link
                    to="/app/knowledge-graph"
                    className="flex items-center justify-between rounded-xl border border-[#E9E2F3] p-3 text-xs font-medium hover:bg-[#FAF8FF] hover:border-[#7047D7] transition-colors"
                  >
                    <span className="flex items-center gap-2">
                      <Network className="h-3.5 w-3.5 text-[#8C62E8]" /> Graph
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#817B91]" />
                  </Link>
                </div>
              </Card>
            </div>
          </div>

          {/* Topics & Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card>
              <h2 className="text-base font-semibold text-[#28243A] mb-3">Extracted Research Topics</h2>
              {overview.research_topics.length === 0 ? (
                <p className="text-sm text-[#817B91]">
                  Topics populate automatically after PDF extraction and LLM research analysis.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {overview.research_topics.map((topic) => (
                    <Badge key={topic} tone="purple">{topic}</Badge>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <div className="flex items-center gap-2 mb-3">
                <Activity className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
                <h2 className="text-base font-semibold text-[#28243A]">Recent Research Activity</h2>
              </div>
              {overview.recent_activity.length === 0 ? (
                <p className="text-sm text-[#817B91]">No recorded activity in this workspace yet.</p>
              ) : (
                <ul className="space-y-2.5 text-sm">
                  {overview.recent_activity.map((act, i) => (
                    <li key={i} className="flex items-center justify-between gap-2 text-xs">
                      <span className="truncate font-medium text-[#28243A]">{act.title}</span>
                      <span className="font-mono-tech shrink-0 text-[#817B91]">
                        {new Date(act.timestamp).toLocaleDateString()}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </>
      ) : null}
    </div>
  );
};
