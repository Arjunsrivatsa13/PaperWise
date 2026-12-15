import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, getAuthToken, setAuthToken } from '../api/client';
import type { User, Workspace } from '../types';

export interface ToastItem {
  id: string;
  title: string;
  variant: 'info' | 'success' | 'error';
}

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  setActiveWorkspaceId: (id: string) => void;
  refreshWorkspaces: () => Promise<Workspace[]>;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  toasts: ToastItem[];
  pushToast: (title: string, variant?: ToastItem['variant']) => void;
  dismissToast: (id: string) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const ACTIVE_WS_KEY = 'paperwise_active_workspace';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceIdState] = useState<string>(
    () => localStorage.getItem(ACTIVE_WS_KEY) || '',
  );
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (title: string, variant: ToastItem['variant'] = 'info') => {
      const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, title, variant }]);
      window.setTimeout(() => dismissToast(id), 4500);
    },
    [dismissToast],
  );

  const setActiveWorkspaceId = useCallback((id: string) => {
    setActiveWorkspaceIdState(id);
    if (id) localStorage.setItem(ACTIVE_WS_KEY, id);
    else localStorage.removeItem(ACTIVE_WS_KEY);
  }, []);

  const refreshWorkspaces = useCallback(async (): Promise<Workspace[]> => {
    const list = await apiRequest<Workspace[]>('/api/workspaces');
    setWorkspaces(list);
    setActiveWorkspaceIdState((curr) => {
      if (curr && list.some((w) => w.id === curr)) return curr;
      const firstId = list[0]?.id || '';
      if (firstId) localStorage.setItem(ACTIVE_WS_KEY, firstId);
      return firstId;
    });
    return list;
  }, []);

  useEffect(() => {
    const boot = async () => {
      const token = getAuthToken();
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const me = await apiRequest<User>('/api/auth/me');
        setUser(me);
        await refreshWorkspaces();
      } catch {
        setAuthToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    void boot();
  }, [refreshWorkspaces]);

  useEffect(() => {
    const onUnauthorized = () => {
      setAuthToken(null);
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId('');
      pushToast('Your session expired. Please sign in again.', 'error');
    };
    window.addEventListener('paperwise:unauthorized', onUnauthorized);
    return () => window.removeEventListener('paperwise:unauthorized', onUnauthorized);
  }, [pushToast, setActiveWorkspaceId]);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setAuthToken(res.access_token);
    setUser(res.user);
    await refreshWorkspaces();
  };

  const register = async (fullName: string, email: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: User }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
    setAuthToken(res.access_token);
    setUser(res.user);
    await refreshWorkspaces();
  };

  const logout = async () => {
    try {
      await apiRequest('/api/auth/logout', { method: 'POST' });
    } catch {
      // ignore
    }
    setAuthToken(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWorkspaceId('');
  };

  const activeWorkspace =
    workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null;

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        workspaces,
        activeWorkspace,
        setActiveWorkspaceId,
        refreshWorkspaces,
        login,
        register,
        logout,
        toasts,
        pushToast,
        dismissToast,
      }}
    >
      {children}
      {/* Accessible live-region toast stack */}
      <div
        aria-live="polite"
        aria-atomic="true"
        className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm pointer-events-none"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`pointer-events-auto flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm shadow-lg transition-all ${
              t.variant === 'error'
                ? 'bg-[#FFF0F7] border-[#E88ABF] text-[#28243A]'
                : t.variant === 'success'
                  ? 'bg-[#F4EEFF] border-[#7047D7]/40 text-[#28243A]'
                  : 'bg-[#FFFFFF] border-[#E9E2F3] text-[#28243A]'
            }`}
          >
            <span className="font-medium leading-snug">{t.title}</span>
            <button
              type="button"
              onClick={() => dismissToast(t.id)}
              aria-label="Dismiss notification"
              className="text-[#817B91] hover:text-[#28243A] text-xs font-semibold px-1.5 py-0.5 rounded"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
