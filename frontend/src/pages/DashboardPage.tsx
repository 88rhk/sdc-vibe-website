import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  MessageSquare,
  Plus,
  Sparkles,
  Star,
  TrendingDown,
  TrendingUp,
  Users,
} from 'lucide-react';
import { apiRequest, buildQuery, formatDate } from '../lib/api';
import { PageHeader, PriorityBadge, SentimentBadge, Skeleton, TrackBadge } from '../components/ui/Badges';
import type { DashboardBreakdown, DashboardSummary, DashboardTrends, SurveySummary } from '../types';

const STAR_COLORS = ['#f43f5e', '#fb923c', '#f59e0b', '#14b8a6', '#4f46e5'];

export function DashboardPage() {
  const [surveys, setSurveys] = useState<SurveySummary[]>([]);
  const [surveyId, setSurveyId] = useState('all');
  const [track, setTrack] = useState('all');
  const [sentiment, setSentiment] = useState('all');

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [trends, setTrends] = useState<DashboardTrends | null>(null);
  const [breakdown, setBreakdown] = useState<DashboardBreakdown | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<SurveySummary[]>('/api/surveys')
      .then(setSurveys)
      .catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    const qs = buildQuery({ survey_id: surveyId, track, sentiment });
    const qsNoSent = buildQuery({ survey_id: surveyId, track });

    Promise.all([
      apiRequest<DashboardSummary>(`/api/dashboard/summary${qs}`),
      apiRequest<DashboardTrends>(`/api/dashboard/trends${qsNoSent}`),
      apiRequest<DashboardBreakdown>(`/api/dashboard/breakdown${qsNoSent}`),
    ])
      .then(([s, t, b]) => {
        if (!active) return;
        setSummary(s);
        setTrends(t);
        setBreakdown(b);
      })
      .catch((err) => {
        if (!active) return;
        setError(err?.message || 'Failed to load dashboard analytics.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [surveyId, track, sentiment]);

  const totalSent = summary
    ? summary.sentiment.positive + summary.sentiment.neutral + summary.sentiment.negative
    : 0;
  const pct = (val: number, total: number) => (total ? Math.round((val / total) * 100) : 0);

  return (
    <div>
      <PageHeader
        title="Feedback Dashboard"
        subtitle="Live analytics, NPS, track comparisons, and top ML recommendations across SDC cohorts."
        actions={
          <>
            <Link to="/admin/advisor" className="btn-secondary">
              <Sparkles className="h-4 w-4 text-brand-600" />
              ML Advisor
            </Link>
            <Link to="/admin/surveys/new" className="btn-primary">
              <Plus className="h-4 w-4" />
              New Survey
            </Link>
          </>
        }
      />

      {/* Global filter bar */}
      <div className="card mb-6 flex flex-wrap items-center gap-3 p-3.5">
        <div className="min-w-[200px] flex-1">
          <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Survey
          </label>
          <select value={surveyId} onChange={(e) => setSurveyId(e.target.value)} className="input py-2">
            <option value="all">All Surveys &amp; Cohorts</option>
            {surveys.map((s) => (
              <option key={s.id} value={s.id}>
                {s.title} ({s.response_count})
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-[160px]">
          <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Track
          </label>
          <select value={track} onChange={(e) => setTrack(e.target.value)} className="input py-2">
            <option value="all">All Tracks</option>
            <option value="Vibe Coding">Vibe Coding</option>
            <option value="Vibe Analysis">Vibe Analysis</option>
            <option value="Both">Both</option>
          </select>
        </div>

        <div className="min-w-[150px]">
          <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Sentiment
          </label>
          <select value={sentiment} onChange={(e) => setSentiment(e.target.value)} className="input py-2">
            <option value="all">All Sentiments</option>
            <option value="positive">Positive</option>
            <option value="neutral">Neutral</option>
            <option value="negative">Negative</option>
          </select>
        </div>

        {(surveyId !== 'all' || track !== 'all' || sentiment !== 'all') && (
          <button
            onClick={() => {
              setSurveyId('all');
              setTrack('all');
              setSentiment('all');
            }}
            className="mt-5 text-xs font-semibold text-brand-600 hover:underline"
          >
            Reset filters
          </button>
        )}
      </div>

      {error && (
        <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading && !summary ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[1, 2, 3, 4].map((i) => (
              <Skeleton key={i} className="h-32" />
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Skeleton className="h-80" />
            <Skeleton className="h-80" />
          </div>
        </div>
      ) : summary ? (
        <div className="space-y-6">
          {/* KPI Summary Row */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="card p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Total Responses
                </span>
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                  <Users className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 text-3xl font-extrabold tabular-nums text-slate-900">
                {summary.total_responses}
              </div>
              <div className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                <span className="font-medium text-emerald-600">{summary.active_surveys} active surveys</span>
                {breakdown?.readiness_pct != null && (
                  <span>· {breakdown.readiness_pct}% feel confident</span>
                )}
              </div>
            </div>

            <div className="card p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Avg Overall Rating
                </span>
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
                  <Star className="h-4 w-4 fill-amber-500 text-amber-500" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-extrabold tabular-nums text-slate-900">
                  {summary.avg_rating.toFixed(2)}
                </span>
                <span className="text-sm font-medium text-slate-400">/ 5.0</span>
              </div>
              <div className="mt-2 flex items-center gap-1.5 text-xs">
                {summary.rating_delta >= 0 ? (
                  <>
                    <TrendingUp className="h-3.5 w-3.5 text-emerald-600" />
                    <span className="font-semibold text-emerald-600">+{summary.rating_delta.toFixed(2)}</span>
                  </>
                ) : (
                  <>
                    <TrendingDown className="h-3.5 w-3.5 text-rose-600" />
                    <span className="font-semibold text-rose-600">{summary.rating_delta.toFixed(2)}</span>
                  </>
                )}
                <span className="text-slate-500">recent vs. earlier</span>
              </div>
            </div>

            <div className="card p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Net Promoter Score
                </span>
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-analysis-50 text-analysis-600">
                  <ArrowUpRight className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="text-3xl font-extrabold tabular-nums text-slate-900">
                  {summary.nps.score > 0 ? `+${summary.nps.score}` : summary.nps.score}
                </span>
                <span className="text-xs text-slate-400">({summary.nps.total} NPS)</span>
              </div>
              <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-slate-100">
                <div
                  className="bg-emerald-500"
                  style={{ width: `${pct(summary.nps.promoters, summary.nps.total)}%` }}
                  title={`Promoters: ${summary.nps.promoters}`}
                />
                <div
                  className="bg-amber-400"
                  style={{ width: `${pct(summary.nps.passives, summary.nps.total)}%` }}
                  title={`Passives: ${summary.nps.passives}`}
                />
                <div
                  className="bg-rose-500"
                  style={{ width: `${pct(summary.nps.detractors, summary.nps.total)}%` }}
                  title={`Detractors: ${summary.nps.detractors}`}
                />
              </div>
              <div className="mt-1.5 flex justify-between text-[11px] tabular-nums text-slate-500">
                <span>P {pct(summary.nps.promoters, summary.nps.total)}%</span>
                <span>Pa {pct(summary.nps.passives, summary.nps.total)}%</span>
                <span>D {pct(summary.nps.detractors, summary.nps.total)}%</span>
              </div>
            </div>

            <div className="card p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Sentiment Split
                </span>
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                  <MessageSquare className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="text-3xl font-extrabold tabular-nums text-emerald-600">
                  {pct(summary.sentiment.positive, totalSent)}%
                </span>
                <span className="text-xs font-medium text-slate-500">positive</span>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                <span>{pct(summary.sentiment.neutral, totalSent)}% neutral</span>
                <span className="text-rose-600 font-medium">
                  {pct(summary.sentiment.negative, totalSent)}% negative
                </span>
              </div>
              {summary.sentiment.mismatches > 0 && (
                <div className="mt-1.5 flex items-center gap-1 text-[11px] font-medium text-amber-700">
                  <AlertTriangle className="h-3 w-3" />
                  {summary.sentiment.mismatches} rating-text mismatches
                </div>
              )}
            </div>
          </div>

          {/* Top ML Advisor Alerts */}
          {summary.top_insights.length > 0 && (
            <div className="card overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
                    <Sparkles className="h-4 w-4" />
                  </div>
                  <div>
                    <h2 className="text-sm font-bold text-slate-900">Top ML Advisor Recommendations</h2>
                    <p className="text-xs text-slate-500">
                      Highest-priority actions surfaced from sentiment, clustering &amp; driver models
                    </p>
                  </div>
                </div>
                <Link
                  to="/admin/advisor"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:text-brand-700"
                >
                  Open Advisor Hub <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
              <div className="grid divide-y divide-slate-100 md:grid-cols-3 md:divide-x md:divide-y-0">
                {summary.top_insights.map((ins) => (
                  <div key={ins.id} className="flex flex-col p-5">
                    <div className="mb-2.5 flex flex-wrap items-center gap-2">
                      <PriorityBadge priority={ins.priority} />
                      <TrackBadge track={ins.track} />
                      {ins.is_preliminary && (
                        <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700 ring-1 ring-inset ring-amber-200">
                          Low n
                        </span>
                      )}
                    </div>
                    <h3 className="text-sm font-semibold text-slate-900">{ins.title}</h3>
                    <p className="mt-1.5 line-clamp-3 flex-1 text-xs leading-relaxed text-slate-600">
                      {ins.suggestion}
                    </p>
                    <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{ins.category}</span>
                      <span className="tabular-nums font-medium text-slate-600">
                        {Math.round(ins.confidence * 100)}% confidence
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Charts Row 1: Trend + Rating Distribution */}
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="card p-5 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Rating &amp; Response Trend</h2>
                  <p className="text-xs text-slate-500">Average overall rating over submission dates</p>
                </div>
              </div>
              <div className="h-72">
                {trends && trends.points.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={trends.points} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                      <defs>
                        <linearGradient id="ratingGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.22} />
                          <stop offset="95%" stopColor="#4f46e5" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis
                        dataKey="date"
                        tick={{ fontSize: 11, fill: '#64748b' }}
                        tickFormatter={(v) => v.slice(5)}
                      />
                      <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '12px',
                          border: '1px solid #e2e8f0',
                          fontSize: '12px',
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="avg_rating"
                        name="Avg Rating"
                        stroke="#4f46e5"
                        strokeWidth={2.5}
                        fill="url(#ratingGrad)"
                        dot={{ r: 3, fill: '#4f46e5' }}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-slate-400">
                    Not enough dated responses yet.
                  </div>
                )}
              </div>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-bold text-slate-900">Rating Distribution</h2>
              <p className="mb-4 text-xs text-slate-500">Breakdown of 1–5 star overall ratings</p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.rating_distribution} margin={{ top: 10, right: 8, left: -24, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: '12px',
                        border: '1px solid #e2e8f0',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="count" name="Responses" radius={[8, 8, 0, 0]}>
                      {summary.rating_distribution.map((entry, idx) => (
                        <Cell key={entry.stars} fill={STAR_COLORS[idx] || '#4f46e5'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Charts Row 2: Track Comparison + Top Feedback Topics */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card p-5">
              <h2 className="text-sm font-bold text-slate-900">Track Comparison by Category</h2>
              <p className="mb-4 text-xs text-slate-500">
                Vibe Coding vs. Vibe Analysis average score (1–5)
              </p>
              <div className="h-72">
                {breakdown && breakdown.categories.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={breakdown.categories} margin={{ top: 10, right: 8, left: -20, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#475569' }} interval={0} angle={-12} textAnchor="end" height={45} />
                      <YAxis domain={[0, 5]} tick={{ fontSize: 11, fill: '#64748b' }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '12px',
                          border: '1px solid #e2e8f0',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '12px' }} />
                      <Bar dataKey="vibe_coding" name="Vibe Coding" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="vibe_analysis" name="Vibe Analysis" fill="#0d9488" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-slate-400">
                    No category scores available.
                  </div>
                )}
              </div>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-bold text-slate-900">Top Extracted Feedback Themes</h2>
              <p className="mb-4 text-xs text-slate-500">
                Most frequently mentioned aspects in participant comments
              </p>
              <div className="h-72">
                {summary.top_topics.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={summary.top_topics}
                      layout="vertical"
                      margin={{ top: 4, right: 16, left: 16, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis
                        type="category"
                        dataKey="topic"
                        width={118}
                        tick={{ fontSize: 11, fill: '#334155' }}
                      />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '12px',
                          border: '1px solid #e2e8f0',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="count" name="Mentions" fill="#7c3aed" radius={[0, 8, 8, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-slate-400">
                    No qualitative topics extracted yet.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Recent Comments & Track Split */}
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="card p-5 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Recent Guest Comments</h2>
                  <p className="text-xs text-slate-500">Latest qualitative feedback with ML sentiment tags</p>
                </div>
                <Link to="/admin/feedback" className="text-xs font-semibold text-brand-600 hover:underline">
                  View all
                </Link>
              </div>
              <div className="divide-y divide-slate-100">
                {summary.recent_comments.map((c) => (
                  <div key={c.id} className="py-3.5 first:pt-0 last:pb-0">
                    <div className="mb-1.5 flex flex-wrap items-center gap-2">
                      <TrackBadge track={c.track_selected} />
                      <SentimentBadge label={c.sentiment_label} />
                      {c.overall_rating != null && (
                        <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-slate-700 tabular-nums">
                          <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                          {c.overall_rating.toFixed(0)}
                        </span>
                      )}
                      {c.mismatch_flag && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700">
                          <AlertTriangle className="h-3 w-3" /> Mismatch
                        </span>
                      )}
                      <span className="ml-auto text-[11px] text-slate-400">
                        {formatDate(c.submitted_at, true)}
                      </span>
                    </div>
                    {c.text_positive && (
                      <p className="text-xs text-slate-700">
                        <span className="font-semibold text-emerald-700">Liked:</span> {c.text_positive}
                      </p>
                    )}
                    {c.text_improvement && (
                      <p className="mt-1 text-xs text-slate-700">
                        <span className="font-semibold text-rose-700">Improve:</span> {c.text_improvement}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="card flex flex-col p-5">
              <h2 className="text-sm font-bold text-slate-900">Response Split by Track</h2>
              <p className="mb-4 text-xs text-slate-500">Participants represented in current filter</p>
              <div className="space-y-3">
                {summary.tracks.map((t) => {
                  const share = pct(t.count, summary.total_responses);
                  const barCls =
                    t.track === 'Vibe Coding'
                      ? 'bg-brand-600'
                      : t.track === 'Vibe Analysis'
                      ? 'bg-analysis-600'
                      : 'bg-violet-600';
                  return (
                    <div key={t.track}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <TrackBadge track={t.track} />
                        <span className="font-semibold tabular-nums text-slate-700">
                          {t.count} ({share}%)
                        </span>
                      </div>
                      <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
                        <div className={`h-full rounded-full ${barCls}`} style={{ width: `${share}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>

              {breakdown && breakdown.highlights.length > 0 && (
                <div className="mt-6 border-t border-slate-100 pt-5">
                  <h3 className="mb-2.5 text-xs font-bold uppercase tracking-wide text-slate-500">
                    Favorite Modules
                  </h3>
                  <ul className="space-y-2">
                    {breakdown.highlights.slice(0, 5).map((h) => (
                      <li key={h.label} className="flex items-center gap-2 text-xs text-slate-700">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-500" />
                        <span className="flex-1 truncate">{h.label}</span>
                        <span className="font-semibold tabular-nums text-slate-500">{h.count}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
