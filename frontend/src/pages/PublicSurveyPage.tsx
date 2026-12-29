import React, { useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Lock, Send, ShieldCheck, Star } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { Skeleton, TrackBadge } from '../components/ui/Badges';
import type { PublicSurvey, Question } from '../types';

function getSubmissionToken(slug: string): string {
  const key = `sdc_sub_${slug}`;
  try {
    let tok = localStorage.getItem(key);
    if (!tok) {
      tok = `guest-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      localStorage.setItem(key, tok);
    }
    return tok;
  } catch {
    return `guest-${Math.random().toString(36).slice(2, 12)}`;
  }
}

export function PublicSurveyPage() {
  const { slug } = useParams<{ slug: string }>();
  const [survey, setSurvey] = useState<PublicSurvey | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [answers, setAnswers] = useState<Record<string, any>>({});
  const [respondentName, setRespondentName] = useState('');
  const [respondentEmail, setRespondentEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [submittedMsg, setSubmittedMsg] = useState('');

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    setLoadError('');
    apiRequest<PublicSurvey>(`/api/public/surveys/${slug}`)
      .then((s) => {
        setSurvey(s);
        try {
          if (localStorage.getItem(`sdc_done_${slug}`) === '1' && s.prevent_duplicates) {
            setSubmittedMsg(s.thank_you_message);
          }
        } catch {
          // ignore
        }
      })
      .catch((err) => setLoadError(err?.message || 'Survey not found.'))
      .finally(() => setLoading(false));
  }, [slug]);

  const answeredCount = useMemo(() => {
    if (!survey) return 0;
    return survey.questions.filter((q) => {
      const val = answers[q.id!];
      if (val === undefined || val === null || val === '') return false;
      if (Array.isArray(val)) return val.length > 0;
      return true;
    }).length;
  }, [survey, answers]);

  const progressPct = survey && survey.questions.length
    ? Math.round((answeredCount / survey.questions.length) * 100)
    : 0;

  const setVal = (qid: string, val: any) => {
    setAnswers((prev) => ({ ...prev, [qid]: val }));
  };

  const toggleMulti = (qid: string, option: string) => {
    setAnswers((prev) => {
      const current: string[] = Array.isArray(prev[qid]) ? prev[qid] : [];
      return {
        ...prev,
        [qid]: current.includes(option) ? current.filter((x) => x !== option) : [...current, option],
      };
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!survey || !slug) return;
    setSubmitError('');

    // Client-side required check
    for (const q of survey.questions) {
      if (!q.required) continue;
      const v = answers[q.id!];
      const missing =
        v === undefined || v === null || v === '' || (Array.isArray(v) && v.length === 0);
      if (missing) {
        setSubmitError(`Please answer: "${q.prompt}"`);
        return;
      }
    }

    const formatted = survey.questions
      .map((q: Question) => {
        const v = answers[q.id!];
        if (v === undefined || v === null || v === '') return null;
        if (q.type === 'rating' || q.type === 'nps' || q.type === 'yes_no') {
          return { question_id: q.id, numeric_value: Number(v) };
        }
        if (q.type === 'multi_choice') {
          return { question_id: q.id, json_value: Array.isArray(v) ? v : [] };
        }
        return { question_id: q.id, text_value: String(v) };
      })
      .filter(Boolean);

    setSubmitting(true);
    try {
      const res = await apiRequest<{ thank_you_message: string }>(
        `/api/public/surveys/${slug}/responses`,
        {
          method: 'POST',
          body: JSON.stringify({
            respondent_name: survey.is_anonymous ? undefined : respondentName || undefined,
            respondent_email: survey.is_anonymous ? undefined : respondentEmail || undefined,
            submission_token: getSubmissionToken(slug),
            answers: formatted,
          }),
        }
      );
      try {
        localStorage.setItem(`sdc_done_${slug}`, '1');
      } catch {
        // ignore
      }
      setSubmittedMsg(res.thank_you_message || survey.thank_you_message);
    } catch (err: any) {
      setSubmitError(err?.message || 'Could not submit your response. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 px-4 py-12">
        <div className="mx-auto max-w-2xl space-y-4">
          <Skeleton className="h-24" />
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </div>
      </div>
    );
  }

  if (loadError || !survey) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <div className="card max-w-md p-8 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-600">
            <AlertCircle className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">Survey unavailable</h1>
          <p className="mt-2 text-sm text-slate-500">
            {loadError || 'We could not find a survey at this link. Please double-check the URL.'}
          </p>
        </div>
      </div>
    );
  }

  if (submittedMsg) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-brand-50 via-white to-analysis-50 px-4 py-12">
        <div className="card max-w-md p-8 text-center">
          <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <div className="mb-2 flex justify-center">
            <TrackBadge track={survey.track} />
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900">Thank you!</h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-600">{submittedMsg}</p>
          <div className="mt-6 rounded-xl bg-slate-50 px-4 py-3 text-xs text-slate-500">
            SDC Vibe Coding &amp; Vibe Analysis Bootcamp
          </div>
        </div>
      </div>
    );
  }

  if (!survey.is_accepting_responses) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <div className="card max-w-md p-8 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
            <Lock className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">{survey.title}</h1>
          <p className="mt-2 text-sm text-slate-500">
            {survey.unavailable_reason || 'This survey is not currently accepting responses.'}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-100/70 via-slate-50 to-slate-50 pb-16">
      {/* Sticky top progress bar */}
      <div className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-2xl items-center gap-3 px-4 py-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-brand-600 to-analysis-600 text-[11px] font-extrabold text-white">
            SDC
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-semibold text-slate-800">{survey.title}</div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-200">
              <div
                className="h-full rounded-full bg-gradient-to-r from-brand-600 to-analysis-500 transition-all duration-300"
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>
          <span className="shrink-0 text-xs font-bold tabular-nums text-slate-500">
            {answeredCount}/{survey.questions.length}
          </span>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mx-auto max-w-2xl space-y-4 px-4 pt-6">
        {/* Intro header */}
        <div className="card overflow-hidden">
          <div className="h-2 bg-gradient-to-r from-brand-600 via-violet-500 to-analysis-500" />
          <div className="p-6">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <TrackBadge track={survey.track} />
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                {survey.cohort}
              </span>
            </div>
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
              {survey.title}
            </h1>
            {(survey.welcome_message || survey.description) && (
              <p className="mt-2.5 text-sm leading-relaxed text-slate-600">
                {survey.welcome_message || survey.description}
              </p>
            )}
            <div className="mt-4 inline-flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              {survey.is_anonymous
                ? 'Anonymous submission — no personal info collected.'
                : 'Optional contact details may be attached below.'}
            </div>
          </div>
        </div>

        {/* Optional identity fields when non-anonymous */}
        {!survey.is_anonymous && (
          <div className="card grid gap-3 p-5 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Name (optional)
              </label>
              <input
                value={respondentName}
                onChange={(e) => setRespondentName(e.target.value)}
                className="input"
                placeholder="Your name"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Email (optional)
              </label>
              <input
                type="email"
                value={respondentEmail}
                onChange={(e) => setRespondentEmail(e.target.value)}
                className="input"
                placeholder="you@example.com"
              />
            </div>
          </div>
        )}

        {/* Questions */}
        {survey.questions.map((q, idx) => {
          const qid = q.id!;
          const val = answers[qid];
          return (
            <div key={qid} className="card p-5 sm:p-6">
              <div className="flex items-start gap-2.5">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-xs font-bold text-slate-600">
                  {idx + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <label className="block text-sm font-semibold text-slate-900">
                    {q.prompt}
                    {q.required && <span className="ml-1 text-rose-500">*</span>}
                  </label>
                  {q.helper_text && <p className="mt-1 text-xs text-slate-500">{q.helper_text}</p>}

                  <div className="mt-4">
                    {q.type === 'rating' && (
                      <div>
                        <div className="flex items-center gap-2 sm:gap-3" role="radiogroup" aria-label={q.prompt}>
                          {[1, 2, 3, 4, 5].map((n) => {
                            const active = Number(val) >= n;
                            return (
                              <button
                                key={n}
                                type="button"
                                aria-label={`${n} out of 5 stars`}
                                onClick={() => setVal(qid, n)}
                                className={`flex h-12 w-12 items-center justify-center rounded-xl border transition active:scale-95 ${
                                  active
                                    ? 'border-amber-300 bg-amber-50 text-amber-500 shadow-sm'
                                    : 'border-slate-200 bg-white text-slate-300 hover:border-slate-300 hover:text-amber-300'
                                }`}
                              >
                                <Star className={`h-6 w-6 ${active ? 'fill-amber-400' : ''}`} />
                              </button>
                            );
                          })}
                        </div>
                        <div className="mt-2 flex max-w-[288px] justify-between text-[11px] font-medium text-slate-400">
                          <span>{q.options?.minLabel || 'Poor'}</span>
                          <span>{q.options?.maxLabel || 'Excellent'}</span>
                        </div>
                      </div>
                    )}

                    {q.type === 'nps' && (
                      <div>
                        <div className="grid grid-cols-6 gap-1.5 sm:grid-cols-11" role="radiogroup" aria-label={q.prompt}>
                          {Array.from({ length: 11 }).map((_, n) => {
                            const selected = val === n;
                            const activeColor =
                              n >= 9
                                ? 'border-emerald-600 bg-emerald-600 text-white'
                                : n >= 7
                                ? 'border-amber-500 bg-amber-500 text-white'
                                : 'border-rose-500 bg-rose-500 text-white';
                            return (
                              <button
                                key={n}
                                type="button"
                                onClick={() => setVal(qid, n)}
                                className={`rounded-xl border py-2.5 text-sm font-bold tabular-nums transition active:scale-95 ${
                                  selected
                                    ? activeColor
                                    : 'border-slate-200 bg-white text-slate-700 hover:border-brand-400'
                                }`}
                              >
                                {n}
                              </button>
                            );
                          })}
                        </div>
                        <div className="mt-2 flex justify-between text-[11px] font-medium text-slate-400">
                          <span>0 · Not at all likely</span>
                          <span>10 · Extremely likely</span>
                        </div>
                      </div>
                    )}

                    {q.type === 'single_choice' && (
                      <div className="space-y-2">
                        {(q.options?.choices || []).map((choice) => {
                          const active = val === choice;
                          return (
                            <button
                              key={choice}
                              type="button"
                              onClick={() => setVal(qid, choice)}
                              className={`flex w-full items-center gap-3 rounded-xl border px-4 py-3 text-left text-sm font-medium transition ${
                                active
                                  ? 'border-brand-500 bg-brand-50 text-brand-900 ring-2 ring-brand-500/20'
                                  : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                              }`}
                            >
                              <span
                                className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${
                                  active ? 'border-brand-600 bg-brand-600' : 'border-slate-300'
                                }`}
                              >
                                {active && <span className="h-1.5 w-1.5 rounded-full bg-white" />}
                              </span>
                              <span>{choice}</span>
                            </button>
                          );
                        })}
                      </div>
                    )}

                    {q.type === 'multi_choice' && (
                      <div className="grid gap-2 sm:grid-cols-2">
                        {(q.options?.choices || []).map((choice) => {
                          const active = Array.isArray(val) && val.includes(choice);
                          return (
                            <button
                              key={choice}
                              type="button"
                              onClick={() => toggleMulti(qid, choice)}
                              className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-left text-xs font-medium transition ${
                                active
                                  ? 'border-brand-500 bg-brand-50 text-brand-900'
                                  : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                              }`}
                            >
                              <span
                                className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border text-[10px] ${
                                  active ? 'border-brand-600 bg-brand-600 text-white' : 'border-slate-300'
                                }`}
                              >
                                {active ? '✓' : ''}
                              </span>
                              <span>{choice}</span>
                            </button>
                          );
                        })}
                      </div>
                    )}

                    {q.type === 'yes_no' && (
                      <div className="flex gap-3">
                        {[
                          { label: 'Yes', num: 1 },
                          { label: 'No', num: 0 },
                        ].map((opt) => (
                          <button
                            key={opt.label}
                            type="button"
                            onClick={() => setVal(qid, opt.num)}
                            className={`flex-1 rounded-xl border px-5 py-3 text-sm font-semibold transition ${
                              val === opt.num
                                ? 'border-brand-600 bg-brand-600 text-white shadow-sm'
                                : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                            }`}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    )}

                    {q.type === 'short_text' && (
                      <input
                        value={val || ''}
                        onChange={(e) => setVal(qid, e.target.value)}
                        className="input"
                        placeholder={q.options?.placeholder || 'Your answer...'}
                      />
                    )}

                    {q.type === 'long_text' && (
                      <textarea
                        rows={3}
                        value={val || ''}
                        onChange={(e) => setVal(qid, e.target.value)}
                        className="input"
                        placeholder={q.options?.placeholder || 'Share your thoughts...'}
                      />
                    )}
                  </div>
                </div>
              </div>
            </div>
          );
        })}

        {submitError && (
          <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{submitError}</span>
          </div>
        )}

        <button type="submit" disabled={submitting} className="btn-primary w-full py-3.5 text-base">
          <Send className="h-4 w-4" />
          {submitting ? 'Submitting feedback...' : 'Submit Feedback'}
        </button>

        <p className="text-center text-xs text-slate-400">
          Powered by SDC Vibe Bootcamp Feedback &amp; ML Advisory Platform
        </p>
      </form>
    </div>
  );
}
