import React, { useEffect, useState } from 'react';
import { Activity, CheckCircle2, Cpu, FolderCog, ShieldAlert, UserCheck } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { LLMStatus, Workspace } from '../types';
import { Badge, Button, Card, ConfirmDialog, PageHeader } from '../components/ui/DesignSystem';

interface TestLLMResult {
  ok: boolean;
  provider: string;
  model: string;
  latency_ms: number;
  sample_reply: string;
}

export const SettingsPage: React.FC = () => {
  const { user, activeWorkspace, workspaces, refreshWorkspaces, setActiveWorkspaceId, pushToast } = useAuth();
  const [llmStatus, setLlmStatus] = useState<LLMStatus | null>(null);
  const [testingLlm, setTestingLlm] = useState(false);
  const [llmTestResult, setLlmTestResult] = useState<TestLLMResult | null>(null);
  const [llmTestError, setLlmTestError] = useState('');
  const [wsName, setWsName] = useState('');
  const [wsDomain, setWsDomain] = useState('');
  const [wsDesc, setWsDesc] = useState('');
  const [savingWs, setSavingWs] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState(false);
  const [deletingWs, setDeletingWs] = useState(false);

  useEffect(() => {
    void apiRequest<LLMStatus>('/api/settings/llm-status')
      .then(setLlmStatus)
      .catch(() => setLlmStatus(null));
  }, []);

  useEffect(() => {
    if (activeWorkspace) {
      setWsName(activeWorkspace.name);
      setWsDomain(activeWorkspace.domain || '');
      setWsDesc(activeWorkspace.description || '');
    }
  }, [activeWorkspace]);

  const handleTestLlm = async () => {
    setTestingLlm(true);
    setLlmTestResult(null);
    setLlmTestError('');
    try {
      const res = await apiRequest<TestLLMResult>('/api/settings/test-llm', { method: 'POST' });
      setLlmTestResult(res);
      pushToast(`Connected to ${res.provider}:${res.model} in ${res.latency_ms}ms.`, 'success');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'LLM diagnostic failed.';
      setLlmTestError(msg);
      pushToast(msg, 'error');
    } finally {
      setTestingLlm(false);
    }
  };

  const handleUpdateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    setSavingWs(true);
    try {
      await apiRequest<Workspace>(`/api/workspaces/${activeWorkspace.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          name: wsName.trim(),
          domain: wsDomain.trim(),
          description: wsDesc.trim(),
        }),
      });
      await refreshWorkspaces();
      pushToast('Workspace settings updated.', 'success');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to update workspace', 'error');
    } finally {
      setSavingWs(false);
    }
  };

  const handleDeleteWorkspace = async () => {
    if (!activeWorkspace || workspaces.length <= 1) return;
    setDeletingWs(true);
    try {
      await apiRequest(`/api/workspaces/${activeWorkspace.id}`, { method: 'DELETE' });
      const remaining = await refreshWorkspaces();
      if (remaining[0]) setActiveWorkspaceId(remaining[0].id);
      setDeleteConfirm(false);
      pushToast('Workspace deleted.', 'success');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete workspace', 'error');
    } finally {
      setDeletingWs(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="SYSTEM CONFIGURATION"
        title="Settings & Engine Diagnostics"
        subtitle="Manage your research workspace, verify live LLM provider connectivity, and inspect RAG runtime parameters."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card>
          <div className="flex items-center gap-2 mb-4">
            <FolderCog className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#28243A]">Active Workspace</h2>
          </div>
          {activeWorkspace ? (
            <form onSubmit={handleUpdateWorkspace} className="space-y-4">
              <div>
                <label htmlFor="set-ws-name" className="block text-xs font-medium text-[#28243A] mb-1">
                  Workspace Name
                </label>
                <input
                  id="set-ws-name"
                  type="text"
                  required
                  value={wsName}
                  onChange={(e) => setWsName(e.target.value)}
                  className="w-full rounded-xl border border-[#E9E2F3] px-3 py-2 text-sm text-[#28243A]"
                />
              </div>
              <div>
                <label htmlFor="set-ws-domain" className="block text-xs font-medium text-[#28243A] mb-1">
                  Research Domain
                </label>
                <input
                  id="set-ws-domain"
                  type="text"
                  value={wsDomain}
                  onChange={(e) => setWsDomain(e.target.value)}
                  className="w-full rounded-xl border border-[#E9E2F3] px-3 py-2 text-sm text-[#28243A]"
                />
              </div>
              <div>
                <label htmlFor="set-ws-desc" className="block text-xs font-medium text-[#28243A] mb-1">
                  Description
                </label>
                <textarea
                  id="set-ws-desc"
                  rows={3}
                  value={wsDesc}
                  onChange={(e) => setWsDesc(e.target.value)}
                  className="w-full rounded-xl border border-[#E9E2F3] px-3 py-2 text-sm text-[#28243A]"
                />
              </div>
              <div className="flex items-center justify-between pt-2">
                {workspaces.length > 1 ? (
                  <Button variant="danger" size="sm" onClick={() => setDeleteConfirm(true)}>
                    Delete Workspace
                  </Button>
                ) : (
                  <span className="text-xs text-[#817B91]">Primary workspace cannot be deleted</span>
                )}
                <Button type="submit" loading={savingWs}>
                  Save Workspace
                </Button>
              </div>
            </form>
          ) : null}
        </Card>

        <div className="space-y-5">
          <Card>
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
                <h2 className="text-base font-semibold text-[#28243A]">LLM &amp; RAG Engine Status</h2>
              </div>
              {llmStatus && (
                <Badge tone={llmStatus.configured ? 'success' : 'pink'}>
                  {llmStatus.configured ? (
                    <>
                      <CheckCircle2 className="h-3 w-3" aria-hidden="true" /> Configured
                    </>
                  ) : (
                    <>
                      <ShieldAlert className="h-3 w-3" aria-hidden="true" /> API Key Needed
                    </>
                  )}
                </Badge>
              )}
            </div>

            {llmStatus ? (
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-3">
                  <dt className="text-[#817B91]">Active LLM Provider</dt>
                  <dd className="font-mono-tech mt-1 font-semibold uppercase text-[#7047D7]">
                    {llmStatus.provider}
                  </dd>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-3">
                  <dt className="text-[#817B91]">Model</dt>
                  <dd className="font-mono-tech mt-1 font-semibold text-[#28243A] truncate">
                    {llmStatus.model}
                  </dd>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-3">
                  <dt className="text-[#817B91]">Embedding Model</dt>
                  <dd className="font-mono-tech mt-1 font-semibold text-[#28243A] truncate">
                    {llmStatus.embedding_model}
                  </dd>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-3">
                  <dt className="text-[#817B91]">Chunking &amp; Top-K</dt>
                  <dd className="font-mono-tech mt-1 font-semibold text-[#28243A]">
                    {llmStatus.chunk_size_tokens} tok / K={llmStatus.rag_top_k}
                  </dd>
                </div>
              </dl>
            ) : (
              <p className="text-xs text-[#817B91]">Unable to query LLM runtime status.</p>
            )}

            <div className="mt-4 flex items-center justify-between gap-3 pt-3 border-t border-[#E9E2F3]">
              <p className="text-[11px] text-[#817B91]">
                Verify live API connectivity to your configured LLM backend.
              </p>
              <Button variant="secondary" size="sm" loading={testingLlm} onClick={() => void handleTestLlm()}>
                <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                Test LLM Connection
              </Button>
            </div>

            {llmTestResult && (
              <div className="mt-3 rounded-xl border border-[#ABEFC6] bg-[#ECFDF3] p-3 text-xs text-[#067647]">
                <p className="font-semibold">
                  Connected ({llmTestResult.provider}:{llmTestResult.model}) · {llmTestResult.latency_ms} ms
                </p>
                <p className="mt-1 text-[#28243A]">{llmTestResult.sample_reply}</p>
              </div>
            )}

            {llmTestError && (
              <div className="mt-3 rounded-xl border border-[#F5C2DE] bg-[#FFF0F7] p-3 text-xs text-[#B4236C]">
                {llmTestError}
              </div>
            )}
          </Card>

          <Card>
            <div className="flex items-center gap-2 mb-3">
              <UserCheck className="h-4 w-4 text-[#7047D7]" aria-hidden="true" />
              <h2 className="text-base font-semibold text-[#28243A]">Researcher Profile</h2>
            </div>
            <dl className="space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-[#817B91]">Full Name</dt>
                <dd className="font-medium text-[#28243A]">{user?.full_name}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#817B91]">Email</dt>
                <dd className="font-medium text-[#28243A]">{user?.email}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#817B91]">Document Isolation</dt>
                <dd className="font-medium text-[#067647]">User &amp; Workspace Scoped</dd>
              </div>
            </dl>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={deleteConfirm}
        onClose={() => setDeleteConfirm(false)}
        onConfirm={() => void handleDeleteWorkspace()}
        loading={deletingWs}
        title="Delete this workspace?"
        description={`All papers, analyses, comparisons, gaps, literature reviews, and conversations inside "${activeWorkspace?.name}" will be permanently removed.`}
      />
    </div>
  );
};
