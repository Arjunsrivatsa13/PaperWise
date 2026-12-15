import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  BookOpen,
  Compass,
  Cpu,
  FileText,
  GitCompare,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Network,
  Plus,
  Settings,
  Sparkles,
  X,
} from 'lucide-react';
import { apiRequest } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import type { LLMStatus, Workspace } from '../../types';
import { Button, Modal } from '../ui/DesignSystem';

const NAV_ITEMS = [
  { to: '/app/overview', label: 'Overview', icon: LayoutDashboard, group: 'Workspace' },
  { to: '/app/papers', label: 'My Papers', icon: FileText, group: 'Workspace' },
  { to: '/app/analysis', label: 'Research Analysis', icon: Sparkles, group: 'Intelligence' },
  { to: '/app/comparison', label: 'Paper Comparison', icon: GitCompare, group: 'Intelligence' },
  { to: '/app/gaps', label: 'Research Gaps', icon: Compass, group: 'Intelligence' },
  { to: '/app/literature', label: 'Literature Review', icon: BookOpen, group: 'Synthesis' },
  { to: '/app/assistant', label: 'AI Research Assistant', icon: MessageSquareText, group: 'Synthesis' },
  { to: '/app/knowledge-graph', label: 'Knowledge Graph', icon: Network, group: 'Synthesis' },
  { to: '/app/settings', label: 'Settings', icon: Settings, group: 'System' },
];

export const DashboardLayout: React.FC = () => {
  const {
    user,
    workspaces,
    activeWorkspace,
    setActiveWorkspaceId,
    refreshWorkspaces,
    logout,
    pushToast,
  } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [wsModalOpen, setWsModalOpen] = useState(false);
  const [wsName, setWsName] = useState('');
  const [wsDomain, setWsDomain] = useState('');
  const [wsDesc, setWsDesc] = useState('');
  const [creatingWs, setCreatingWs] = useState(false);
  const [llmStatus, setLlmStatus] = useState<LLMStatus | null>(null);

  useEffect(() => {
    void apiRequest<LLMStatus>('/api/settings/llm-status')
      .then(setLlmStatus)
      .catch(() => setLlmStatus(null));
  }, []);

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wsName.trim()) return;
    setCreatingWs(true);
    try {
      const created = await apiRequest<Workspace>('/api/workspaces', {
        method: 'POST',
        body: JSON.stringify({
          name: wsName.trim(),
          domain: wsDomain.trim() || undefined,
          description: wsDesc.trim() || undefined,
        }),
      });
      await refreshWorkspaces();
      setActiveWorkspaceId(created.id);
      setWsName('');
      setWsDomain('');
      setWsDesc('');
      setWsModalOpen(false);
      pushToast(`Workspace "${created.name}" created`, 'success');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to create workspace', 'error');
    } finally {
      setCreatingWs(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/auth');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#FAF8FF] border-r border-[#E9E2F3]">
      {/* Brand Lockup */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-[#E9E2F3] bg-[#FFFFFF]">
        <NavLink to="/" className="flex items-center gap-3 group">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#7047D7] via-[#8C62E8] to-[#E88ABF] text-white font-bold text-sm shadow-[0_4px_12px_rgba(112,71,215,0.28)]">
            P
          </div>
          <div>
            <span className="block text-sm font-bold tracking-tight text-[#28243A] group-hover:text-[#7047D7] transition-colors">
              PAPERWISE
            </span>
            <span className="font-mono-tech block text-[10px] font-medium uppercase tracking-wider text-[#817B91]">
              Intelligence OS
            </span>
          </div>
        </NavLink>
        <button
          type="button"
          onClick={() => setMobileMenuOpen(false)}
          aria-label="Close navigation menu"
          className="lg:hidden rounded-lg p-1.5 text-[#817B91] hover:bg-[#F4EEFF]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {/* Workspace Switcher */}
      <div className="px-4 py-3.5 border-b border-[#E9E2F3] bg-[#FFFFFF]/80">
        <div className="flex items-center justify-between mb-1.5">
          <label
            htmlFor="workspace-select"
            className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#817B91]"
          >
            Active Corpus
          </label>
          <button
            type="button"
            onClick={() => setWsModalOpen(true)}
            className="inline-flex items-center gap-1 rounded-md bg-[#F4EEFF] px-2 py-0.5 text-[11px] font-semibold text-[#7047D7] hover:bg-[#EAE0FF]"
          >
            <Plus className="h-3 w-3" aria-hidden="true" />
            New
          </button>
        </div>
        <select
          id="workspace-select"
          value={activeWorkspace?.id || ''}
          onChange={(e) => setActiveWorkspaceId(e.target.value)}
          className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3 py-2 text-xs font-medium text-[#28243A] hover:border-[#8C62E8] transition-colors"
        >
          {workspaces.map((ws) => (
            <option key={ws.id} value={ws.id}>
              {ws.name} ({ws.document_count})
            </option>
          ))}
        </select>
      </div>

      {/* Navigation Rail with Framer Motion shared pill */}
      <nav aria-label="Research Workspace Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = location.pathname === item.to;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileMenuOpen(false)}
              className={`relative flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-[13px] font-medium transition-colors ${
                isActive ? 'text-[#7047D7] font-semibold' : 'text-[#28243A]/75 hover:text-[#7047D7]'
              }`}
            >
              {isActive && (
                <motion.span
                  layoutId="sidebar-active-pill"
                  transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                  className="absolute inset-0 rounded-xl bg-[#FFFFFF] border border-[#E9E2F3] shadow-[0_2px_10px_rgba(112,71,215,0.08)]"
                />
              )}
              <Icon className="relative z-10 h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="relative z-10">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Engine Status Strip */}
      {llmStatus && (
        <div className="mx-3 mb-3 rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] p-3">
          <div className="flex items-center justify-between text-[11px]">
            <span className="flex items-center gap-1.5 font-semibold text-[#28243A]">
              <Cpu className="h-3.5 w-3.5 text-[#7047D7]" aria-hidden="true" />
              <span className="uppercase">{llmStatus.provider}</span>
            </span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                llmStatus.configured
                  ? 'bg-[#ECFDF3] text-[#067647]'
                  : 'bg-[#FFF0F7] text-[#B4236C]'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  llmStatus.configured ? 'bg-[#12B76A]' : 'bg-[#E88ABF]'
                }`}
              />
              {llmStatus.configured ? 'Ready' : 'Key Required'}
            </span>
          </div>
          <p className="font-mono-tech mt-1 truncate text-[10px] text-[#817B91]">
            {llmStatus.model}
          </p>
        </div>
      )}

      {/* Account Footer */}
      <div className="border-t border-[#E9E2F3] bg-[#FFFFFF] p-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#F4EEFF] border border-[#E9E2F3] text-xs font-bold text-[#7047D7]">
              {(user?.full_name || 'R').slice(0, 1).toUpperCase()}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-[#28243A]">{user?.full_name}</p>
              <p className="truncate text-[11px] text-[#817B91]">{user?.email}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            aria-label="Log out"
            className="rounded-lg p-2 text-[#817B91] hover:bg-[#FFF0F7] hover:text-[#B4236C] transition-colors"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#FFFFFF] text-[#28243A] flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-68 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#FAF8FF]/70 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-72 max-w-[85vw] h-full shadow-xl">{sidebarContent}</aside>
        </div>
      )}

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0 bg-[#FFFFFF]">
        {/* Top Ambient Header Bar */}
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#E9E2F3] bg-[#FFFFFF]/90 backdrop-blur-md px-4 sm:px-8 py-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden rounded-lg border border-[#E9E2F3] p-2 text-[#28243A]"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <div className="flex items-center gap-2 min-w-0 text-xs">
              <span className="font-mono-tech hidden sm:inline text-[10px] uppercase tracking-wider text-[#817B91]">
                Workspace /
              </span>
              <span className="truncate font-semibold text-[#28243A]">
                {activeWorkspace?.name || 'Loading...'}
              </span>
              {activeWorkspace?.domain && (
                <span className="hidden md:inline-flex items-center rounded-full bg-[#F4EEFF] px-2.5 py-0.5 text-[11px] font-medium text-[#7047D7]">
                  {activeWorkspace.domain}
                </span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs text-[#817B91]">
            <span className="font-mono-tech hidden sm:inline rounded-lg border border-[#E9E2F3] bg-[#FAF8FF] px-2.5 py-1 text-[11px] text-[#28243A]">
              {activeWorkspace?.document_count ?? 0} paper{(activeWorkspace?.document_count ?? 0) === 1 ? '' : 's'}
            </span>
          </div>
        </header>

        <main className="flex-1 px-4 py-7 sm:px-8 lg:px-10 max-w-7xl w-full mx-auto">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
          >
            <Outlet />
          </motion.div>
        </main>
      </div>

      {/* Create Workspace Modal */}
      <Modal
        open={wsModalOpen}
        onClose={() => setWsModalOpen(false)}
        title="Create Research Workspace"
        maxWidthClass="w-full max-w-md"
      >
        <form onSubmit={handleCreateWorkspace} className="space-y-4">
          <div>
            <label htmlFor="ws-name" className="block text-sm font-medium text-[#28243A] mb-1">
              Workspace Name
            </label>
            <input
              id="ws-name"
              type="text"
              required
              minLength={2}
              value={wsName}
              onChange={(e) => setWsName(e.target.value)}
              placeholder="e.g., Multimodal LLM Reasoning Survey"
              className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#28243A]"
            />
          </div>
          <div>
            <label htmlFor="ws-domain" className="block text-sm font-medium text-[#28243A] mb-1">
              Research Domain
            </label>
            <input
              id="ws-domain"
              type="text"
              value={wsDomain}
              onChange={(e) => setWsDomain(e.target.value)}
              placeholder="e.g., Natural Language Processing"
              className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#28243A]"
            />
          </div>
          <div>
            <label htmlFor="ws-desc" className="block text-sm font-medium text-[#28243A] mb-1">
              Description
            </label>
            <textarea
              id="ws-desc"
              rows={3}
              value={wsDesc}
              onChange={(e) => setWsDesc(e.target.value)}
              placeholder="Objectives and scope for this literature collection..."
              className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#28243A]"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setWsModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={creatingWs}>
              Create Workspace
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
