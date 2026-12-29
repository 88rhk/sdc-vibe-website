import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Check,
  ClipboardList,
  Copy,
  CopyPlus,
  Edit3,
  ExternalLink,
  Plus,
  Power,
  QrCode,
  Rocket,
  Star,
  Trash2,
} from 'lucide-react';
import { apiRequest, formatDate } from '../lib/api';
import { useAuth } from '../lib/auth';
import { EmptyState, PageHeader, Skeleton, StatusBadge, TrackBadge } from '../components/ui/Badges';
import { ShareQRModal } from '../components/ui/ShareQRModal';
import type { SurveySummary } from '../types';

export function SurveysPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const navigate = useNavigate();

  const [surveys, setSurveys] = useState<SurveySummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [qrSurvey, setQrSurvey] = useState<SurveySummary | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState('');

  const load = () => {
    setLoading(true);
    apiRequest<SurveySummary[]>('/api/surveys')
      .then(setSurveys)
      .catch((err) => setError(err?.message || 'Could not load surveys.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const copyLink = async (s: SurveySummary) => {
    const url = `${window.location.origin}/s/${s.slug}`;
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      const inp = document.createElement('input');
      inp.value = url;
      document.body.appendChild(inp);
      inp.select();
      document.execCommand('copy');
      inp.remove();
    }
    setCopiedId(s.id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  const act = async (s: SurveySummary, action: 'publish' | 'close' | 'duplicate' | 'delete') => {
    setError('');
    if (action === 'delete' && !window.confirm(`Delete "${s.title}" and all its responses?`)) return;
    setBusyId(s.id);
    try {
      if (action === 'publish') await apiRequest(`/api/surveys/${s.id}/publish`, { method: 'POST' });
      if (action === 'close') await apiRequest(`/api/surveys/${s.id}/close`, { method: 'POST' });
      if (action === 'duplicate') {
        const copy = await apiRequest<SurveySummary>(`/api/surveys/${s.id}/duplicate`, { method: 'POST' });
        navigate(`/admin/surveys/${copy.id}/edit`);
        return;
      }
      if (action === 'delete') await apiRequest(`/api/surveys/${s.id}`, { method: 'DELETE' });
      load();
    } catch (err: any) {
      setError(err?.message || 'Action failed.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Surveys"
        subtitle="Create, publish, and share mobile-ready guest feedback links and QR codes."
        actions={
          isAdmin && (
            <Link to="/admin/surveys/new" className="btn-primary">
              <Plus className="h-4 w-4" />
              Create Survey
            </Link>
          )
        }
      />

      {error && (
        <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-48" />
          ))}
        </div>
      ) : surveys.length === 0 ? (
        <EmptyState
          icon={<ClipboardList className="h-6 w-6" />}
          title="No surveys yet"
          description="Launch your first feedback survey from the pre-built SDC Vibe Bootcamp template or build one from scratch."
          action={
            isAdmin && (
              <Link to="/admin/surveys/new" className="btn-primary">
                <Plus className="h-4 w-4" />
                Create your first survey
              </Link>
            )
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {surveys.map((s) => (
            <div key={s.id} className="card flex flex-col p-5 transition hover:border-slate-300">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={s.status} />
                <TrackBadge track={s.track} />
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                  {s.cohort}
                </span>
                <span className="ml-auto text-[11px] text-slate-400">
                  Updated {formatDate(s.updated_at)}
                </span>
              </div>

              <h3 className="mt-3 text-base font-bold text-slate-900">{s.title}</h3>
              <p className="mt-1 line-clamp-2 text-xs text-slate-500">
                {s.description || 'No description added.'}
              </p>

              <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl bg-slate-50 p-3 text-center">
                <div>
                  <div className="text-lg font-extrabold tabular-nums text-slate-900">
                    {s.response_count}
                  </div>
                  <div className="text-[11px] text-slate-500">Responses</div>
                </div>
                <div>
                  <div className="flex items-center justify-center gap-1 text-lg font-extrabold tabular-nums text-slate-900">
                    {s.avg_rating != null ? (
                      <>
                        {s.avg_rating.toFixed(1)}
                        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                      </>
                    ) : (
                      '—'
                    )}
                  </div>
                  <div className="text-[11px] text-slate-500">Avg Rating</div>
                </div>
                <div>
                  <div className="text-lg font-extrabold tabular-nums text-slate-900">
                    {s.nps_score != null ? (s.nps_score > 0 ? `+${s.nps_score}` : s.nps_score) : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">NPS</div>
                </div>
              </div>

              <div className="mt-3 flex items-center gap-1.5 rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 font-mono text-[11px] text-slate-500">
                <span className="truncate flex-1">/s/{s.slug}</span>
                <a
                  href={`/s/${s.slug}`}
                  target="_blank"
                  rel="noreferrer"
                  title="Open guest link"
                  className="text-slate-400 hover:text-brand-600"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3.5">
                <button onClick={() => copyLink(s)} className="btn-secondary px-3 py-1.5 text-xs">
                  {copiedId === s.id ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedId === s.id ? 'Copied' : 'Copy Link'}
                </button>
                <button onClick={() => setQrSurvey(s)} className="btn-secondary px-3 py-1.5 text-xs">
                  <QrCode className="h-3.5 w-3.5" />
                  QR Code
                </button>

                {isAdmin && (
                  <>
                    <Link
                      to={`/admin/surveys/${s.id}/edit`}
                      className="btn-secondary px-3 py-1.5 text-xs"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      Edit
                    </Link>

                    {s.status !== 'active' ? (
                      <button
                        disabled={busyId === s.id}
                        onClick={() => act(s, 'publish')}
                        className="btn-primary px-3 py-1.5 text-xs"
                      >
                        <Rocket className="h-3.5 w-3.5" />
                        Publish
                      </button>
                    ) : (
                      <button
                        disabled={busyId === s.id}
                        onClick={() => act(s, 'close')}
                        className="btn-secondary px-3 py-1.5 text-xs text-amber-700 hover:bg-amber-50"
                      >
                        <Power className="h-3.5 w-3.5" />
                        Close
                      </button>
                    )}

                    <button
                      disabled={busyId === s.id}
                      onClick={() => act(s, 'duplicate')}
                      title="Duplicate survey"
                      className="ml-auto rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    >
                      <CopyPlus className="h-4 w-4" />
                    </button>
                    <button
                      disabled={busyId === s.id}
                      onClick={() => act(s, 'delete')}
                      title="Delete survey"
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {qrSurvey && <ShareQRModal survey={qrSurvey} onClose={() => setQrSurvey(null)} />}
    </div>
  );
}
