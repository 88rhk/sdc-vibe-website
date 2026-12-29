import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Download,
  Search,
  Star,
  X,
} from 'lucide-react';
import { apiRequest, buildQuery, downloadExport, formatDate } from '../lib/api';
import { PageHeader, SentimentBadge, Skeleton, TrackBadge } from '../components/ui/Badges';
import type { ResponseItem, SurveySummary } from '../types';

interface ResponsePage {
  items: ResponseItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export function FeedbackPage() {
  const [surveys, setSurveys] = useState<SurveySummary[]>([]);
  const [surveyId, setSurveyId] = useState('all');
  const [track, setTrack] = useState('all');
  const [sentiment, setSentiment] = useState('all');
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [page, setPage] = useState(1);

  const [data, setData] = useState<ResponsePage | null>(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<ResponseItem | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    apiRequest<SurveySummary[]>('/api/surveys').then(setSurveys).catch(() => {});
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    setLoading(true);
    const qs = buildQuery({
      survey_id: surveyId,
      track,
      sentiment,
      search: debouncedSearch,
      page,
      page_size: 12,
    });
    apiRequest<ResponsePage>(`/api/responses${qs}`)
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [surveyId, track, sentiment, debouncedSearch, page]);

  const openDetail = async (item: ResponseItem) => {
    setSelected(item);
    try {
      const full = await apiRequest<ResponseItem>(`/api/responses/${item.id}`);
      setSelected(full);
    } catch {
      // keep summary item
    }
  };

  const handleExport = async (format: 'csv' | 'json') => {
    setExporting(true);
    try {
      await downloadExport(format, {
        survey_id: surveyId,
        track,
        sentiment,
        search: debouncedSearch,
      });
    } finally {
      setExporting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Feedback Explorer"
        subtitle="Search, filter, inspect individual submissions, and export clean CSV/JSON datasets."
        actions={
          <>
            <button disabled={exporting} onClick={() => handleExport('csv')} className="btn-secondary">
              <Download className="h-4 w-4" />
              Export CSV
            </button>
            <button disabled={exporting} onClick={() => handleExport('json')} className="btn-secondary">
              <Download className="h-4 w-4" />
              Export JSON
            </button>
          </>
        }
      />

      {/* Filter bar */}
      <div className="card mb-5 grid gap-3 p-4 md:grid-cols-12">
        <div className="relative md:col-span-4">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search comments, session, or keywords..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="input pl-10"
          />
        </div>
        <div className="md:col-span-3">
          <select
            value={surveyId}
            onChange={(e) => {
              setSurveyId(e.target.value);
              setPage(1);
            }}
            className="input"
          >
            <option value="all">All Surveys</option>
            {surveys.map((s) => (
              <option key={s.id} value={s.id}>
                {s.title}
              </option>
            ))}
          </select>
        </div>
        <div className="md:col-span-3">
          <select
            value={track}
            onChange={(e) => {
              setTrack(e.target.value);
              setPage(1);
            }}
            className="input"
          >
            <option value="all">All Tracks</option>
            <option value="Vibe Coding">Vibe Coding</option>
            <option value="Vibe Analysis">Vibe Analysis</option>
            <option value="Both">Both</option>
          </select>
        </div>
        <div className="md:col-span-2">
          <select
            value={sentiment}
            onChange={(e) => {
              setSentiment(e.target.value);
              setPage(1);
            }}
            className="input"
          >
            <option value="all">All Sentiment</option>
            <option value="positive">Positive</option>
            <option value="neutral">Neutral</option>
            <option value="negative">Negative</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <th className="px-4 py-3">Date / Session</th>
                <th className="px-4 py-3">Track</th>
                <th className="px-4 py-3">Rating / NPS</th>
                <th className="px-4 py-3">Sentiment</th>
                <th className="px-4 py-3">Comment Preview</th>
                <th className="px-4 py-3">Topics</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <tr key={i}>
                    <td colSpan={6} className="px-4 py-3">
                      <Skeleton className="h-9" />
                    </td>
                  </tr>
                ))
              ) : data && data.items.length > 0 ? (
                data.items.map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => openDetail(item)}
                    className="cursor-pointer transition hover:bg-brand-50/30"
                  >
                    <td className="px-4 py-3.5">
                      <div className="text-xs font-semibold text-slate-900">
                        {formatDate(item.submitted_at, true)}
                      </div>
                      <div className="text-[11px] text-slate-500">{item.session_label}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <TrackBadge track={item.track_selected} />
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2 tabular-nums">
                        {item.overall_rating != null && (
                          <span className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2 py-0.5 text-xs font-bold text-amber-800">
                            <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                            {item.overall_rating}
                          </span>
                        )}
                        {item.nps != null && (
                          <span className="text-xs font-medium text-slate-500">NPS {item.nps}</span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-col items-start gap-1">
                        <SentimentBadge label={item.sentiment_label} />
                        {item.mismatch_flag && (
                          <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-amber-700">
                            <AlertTriangle className="h-3 w-3" /> Mismatch
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="max-w-xs px-4 py-3.5">
                      <p className="line-clamp-2 text-xs text-slate-700">
                        {item.text_improvement || item.text_positive || item.other_texts[0] || (
                          <span className="italic text-slate-400">No text comment</span>
                        )}
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-wrap gap-1">
                        {item.topics.slice(0, 2).map((t) => (
                          <span
                            key={t}
                            className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600"
                          >
                            {t}
                          </span>
                        ))}
                        {item.topics.length > 2 && (
                          <span className="text-[11px] text-slate-400">+{item.topics.length - 2}</span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="px-6 py-12 text-center text-sm text-slate-500">
                    No submissions match the selected filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && (
          <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
            <span>
              Showing <strong className="text-slate-800">{data.items.length}</strong> of{' '}
              <strong className="text-slate-800">{data.total}</strong> responses
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="btn-secondary px-2.5 py-1.5 text-xs"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Prev
              </button>
              <span className="tabular-nums font-medium text-slate-700">
                Page {data.page} / {data.total_pages}
              </span>
              <button
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="btn-secondary px-2.5 py-1.5 text-xs"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Slide-over Detail Drawer */}
      {selected && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm"
          onClick={() => setSelected(null)}
        >
          <div
            className="flex h-full w-full max-w-lg flex-col overflow-y-auto bg-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="sticky top-0 z-10 flex items-start justify-between border-b border-slate-100 bg-white px-6 py-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <TrackBadge track={selected.track_selected} />
                  <SentimentBadge label={selected.sentiment_label} />
                </div>
                <h2 className="mt-2 text-base font-bold text-slate-900">{selected.survey_title}</h2>
                <p className="text-xs text-slate-500">
                  {selected.session_label} · {formatDate(selected.submitted_at, true)}
                </p>
              </div>
              <button
                aria-label="Close detail"
                onClick={() => setSelected(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-5 p-6">
              {/* ML Tags box */}
              <div className="rounded-2xl border border-slate-200/80 bg-slate-50 p-4">
                <div className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                  ML Analysis Tags
                </div>
                <div className="grid grid-cols-3 gap-3 text-xs">
                  <div>
                    <div className="text-slate-500">Polarity Score</div>
                    <div className="mt-0.5 text-sm font-bold tabular-nums text-slate-900">
                      {selected.sentiment_score > 0 ? '+' : ''}
                      {selected.sentiment_score.toFixed(2)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Confidence</div>
                    <div className="mt-0.5 text-sm font-bold tabular-nums text-slate-900">
                      {Math.round(selected.confidence * 100)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">NPS</div>
                    <div className="mt-0.5 text-sm font-bold tabular-nums text-slate-900">
                      {selected.nps != null ? `${selected.nps} / 10` : '—'}
                    </div>
                  </div>
                </div>
                {selected.topics.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {selected.topics.map((t) => (
                      <span
                        key={t}
                        className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-700 ring-1 ring-inset ring-slate-200"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                )}
                {selected.mismatch_flag && (
                  <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{selected.mismatch_reason}</span>
                  </div>
                )}
              </div>

              {/* Full Answers */}
              <div>
                <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-500">
                  Submitted Answers
                </div>
                <div className="space-y-3">
                  {selected.full_answers ? (
                    selected.full_answers.map((ans) => (
                      <div key={ans.question_id} className="rounded-xl border border-slate-200/80 p-3.5">
                        <div className="flex items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                          <span>{ans.category}</span>
                          <span>{ans.type.replace('_', ' ')}</span>
                        </div>
                        <div className="mt-1 text-xs font-semibold text-slate-800">{ans.prompt}</div>
                        <div className="mt-2 text-sm text-slate-900">
                          {ans.type === 'rating' && ans.numeric_value != null && (
                            <span className="inline-flex items-center gap-1 font-bold text-amber-700">
                              <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                              {ans.numeric_value} / 5
                            </span>
                          )}
                          {ans.type === 'nps' && ans.numeric_value != null && (
                            <span className="font-bold text-brand-700">{ans.numeric_value} / 10</span>
                          )}
                          {ans.type === 'yes_no' && ans.numeric_value != null && (
                            <span className="font-semibold">{ans.numeric_value >= 0.5 ? 'Yes' : 'No'}</span>
                          )}
                          {(ans.type === 'short_text' || ans.type === 'long_text' || ans.type === 'single_choice') && (
                            <span>{ans.text_value || '—'}</span>
                          )}
                          {ans.type === 'multi_choice' && Array.isArray(ans.json_value) && (
                            <div className="flex flex-wrap gap-1.5">
                              {ans.json_value.map((v, i) => (
                                <span
                                  key={i}
                                  className="rounded-lg bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-700"
                                >
                                  {String(v)}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    ))
                  ) : (
                    <Skeleton className="h-40" />
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
