import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, Lock, Mail, Sparkles } from 'lucide-react';
import { useAuth } from '../lib/auth';

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@sdcvibe.com');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (user) return <Navigate to="/admin" replace />;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/admin', { replace: true });
    } catch (err: any) {
      setError(err?.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string, demoPassword: string) => {
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError('');
  };

  return (
    <div className="flex min-h-screen">
      {/* Left brand panel */}
      <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-slate-950 p-12 text-white lg:flex">
        <div className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-brand-600/30 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-analysis-600/25 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-analysis-500 text-sm font-extrabold">
            SDC
          </div>
          <div>
            <div className="text-base font-bold">SDC Vibe Bootcamp</div>
            <div className="text-xs text-slate-400">Feedback &amp; ML Advisory Platform</div>
          </div>
        </div>

        <div className="relative max-w-md">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs font-medium text-brand-200">
            <Sparkles className="h-3.5 w-3.5" />
            ML-Powered Cohort Intelligence
          </div>
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight">
            Turn participant feedback into your next great cohort.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-300">
            Build custom surveys, share mobile-friendly QR links with guests, track live NPS across{' '}
            <span className="font-semibold text-brand-200">Vibe Coding</span> and{' '}
            <span className="font-semibold text-teal-200">Vibe Analysis</span>, and act on
            evidence-backed ML recommendations.
          </p>

          <div className="mt-8 grid grid-cols-3 gap-4 border-t border-white/10 pt-6">
            <div>
              <div className="text-2xl font-bold tabular-nums">QR</div>
              <div className="mt-0.5 text-xs text-slate-400">Instant guest links</div>
            </div>
            <div>
              <div className="text-2xl font-bold tabular-nums">NLP</div>
              <div className="mt-0.5 text-xs text-slate-400">Sentiment &amp; themes</div>
            </div>
            <div>
              <div className="text-2xl font-bold tabular-nums">SHAP</div>
              <div className="mt-0.5 text-xs text-slate-400">Key driver analysis</div>
            </div>
          </div>
        </div>

        <div className="relative text-xs text-slate-500">
          SDC Vibe Coding &amp; Vibe Analysis Bootcamp
        </div>
      </div>

      {/* Right login form */}
      <div className="flex flex-1 flex-col items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-analysis-600 text-sm font-extrabold text-white">
              SDC
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900">SDC Vibe Bootcamp</div>
              <div className="text-xs text-slate-500">Admin Portal</div>
            </div>
          </div>

          <h2 className="text-2xl font-bold tracking-tight text-slate-900">Sign in to Admin</h2>
          <p className="mt-1.5 text-sm text-slate-500">
            Access surveys, analytics, and ML improvement advice.
          </p>

          {error && (
            <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input pl-10"
                  placeholder="admin@sdcvibe.com"
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input pl-10"
                  placeholder="Enter password"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
              {submitting ? 'Signing in...' : 'Sign in'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-6 rounded-2xl border border-slate-200/80 bg-white p-4">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Demo Credentials
            </div>
            <div className="mt-2.5 space-y-2">
              <button
                type="button"
                onClick={() => fillDemo('admin@sdcvibe.com', 'admin123')}
                className="flex w-full items-center justify-between rounded-xl border border-slate-200 px-3 py-2 text-left text-xs transition hover:border-brand-300 hover:bg-brand-50/40"
              >
                <div>
                  <div className="font-semibold text-slate-800">Admin (Full Access)</div>
                  <div className="text-slate-500">admin@sdcvibe.com · admin123</div>
                </div>
                <span className="font-medium text-brand-600">Fill</span>
              </button>
              <button
                type="button"
                onClick={() => fillDemo('mentor@sdcvibe.com', 'mentor123')}
                className="flex w-full items-center justify-between rounded-xl border border-slate-200 px-3 py-2 text-left text-xs transition hover:border-teal-300 hover:bg-teal-50/40"
              >
                <div>
                  <div className="font-semibold text-slate-800">Mentor / Viewer (Read-only)</div>
                  <div className="text-slate-500">mentor@sdcvibe.com · mentor123</div>
                </div>
                <span className="font-medium text-analysis-600">Fill</span>
              </button>
            </div>
          </div>

          <p className="mt-6 text-center text-xs text-slate-500">
            Looking to take a survey?{' '}
            <a href="/s/sdc-vibe-cohort-3" className="font-semibold text-brand-600 hover:underline">
              Open sample guest form
            </a>
          </p>
        </div>
      </div>
    </div>
  );
}
