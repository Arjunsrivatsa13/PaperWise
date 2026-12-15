import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button, Card } from '../components/ui/DesignSystem';

export const AuthPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialMode = searchParams.get('mode') === 'register' ? 'register' : 'login';
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const { login, register, pushToast } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    if (mode === 'register') {
      if (fullName.trim().length < 2) {
        setErrorMsg('Full name must be at least 2 characters long.');
        return;
      }
      if (password.length < 8) {
        setErrorMsg('Password must be at least 8 characters long.');
        return;
      }
      if (new TextEncoder().encode(password).length > 72) {
        setErrorMsg('Password must be at most 72 bytes long.');
        return;
      }
    }
    setSubmitting(true);
    try {
      if (mode === 'register') {
        await register(fullName.trim(), email.trim(), password);
        pushToast('Account created and starter workspace initialized.', 'success');
      } else {
        await login(email.trim(), password);
        pushToast('Welcome back to PAPERWISE.', 'success');
      }
      navigate('/app/overview');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen pw-aurora-light flex flex-col justify-center px-4 py-12">
      <div className="mx-auto w-full max-w-md">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#817B91] hover:text-[#7047D7] mb-6"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to PAPERWISE Home
        </Link>

        <Card className="p-7 bg-[#FFFFFF]/95 backdrop-blur-md">
          <div className="flex items-center gap-3 mb-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#7047D7] via-[#8C62E8] to-[#E88ABF] text-white font-bold shadow-[0_4px_12px_rgba(112,71,215,0.28)]">
              P
            </div>
            <div>
              <h1 className="font-editorial text-2xl font-semibold text-[#28243A]">
                {mode === 'login' ? 'Sign in to PAPERWISE' : 'Create your account'}
              </h1>
              <p className="font-mono-tech text-[10px] uppercase tracking-wider text-[#817B91]">
                Research Intelligence LLM Studio
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-1 mb-6" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              onClick={() => {
                setMode('login');
                setErrorMsg('');
              }}
              className={`rounded-lg py-2 text-xs font-semibold transition-colors ${
                mode === 'login' ? 'bg-[#FFFFFF] text-[#7047D7] shadow-xs' : 'text-[#817B91]'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              onClick={() => {
                setMode('register');
                setErrorMsg('');
              }}
              className={`rounded-lg py-2 text-xs font-semibold transition-colors ${
                mode === 'register' ? 'bg-[#FFFFFF] text-[#7047D7] shadow-xs' : 'text-[#817B91]'
              }`}
            >
              Register
            </button>
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="mb-4 rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-3.5 py-2.5 text-xs font-medium text-[#B4236C]"
            >
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label htmlFor="auth-name" className="block text-sm font-medium text-[#28243A] mb-1">
                  Full name
                </label>
                <input
                  id="auth-name"
                  name="name"
                  type="text"
                  required
                  minLength={2}
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Dr. Jane Doe"
                  className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#28243A]"
                />
              </div>
            )}

            <div>
              <label htmlFor="auth-email" className="block text-sm font-medium text-[#28243A] mb-1">
                Email address
              </label>
              <input
                id="auth-email"
                name="email"
                type="email"
                required
                autoComplete="email"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="researcher@university.edu"
                className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#28243A]"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="auth-password" className="text-sm font-medium text-[#28243A]">
                  Password
                </label>
                {mode === 'register' && (
                  <span id="pwd-hint" className="text-[11px] text-[#817B91]">
                    Minimum 8 characters
                  </span>
                )}
              </div>
              <div className="relative">
                <input
                  id="auth-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                  aria-describedby={mode === 'register' ? 'pwd-hint' : undefined}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 pr-11 text-sm text-[#28243A]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-pressed={showPassword}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-[#817B91] hover:text-[#28243A]"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              </div>
            </div>

            <Button type="submit" size="lg" loading={submitting} className="w-full mt-2">
              {mode === 'login' ? 'Sign In to Workspace' : 'Create Research Account'}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
};
