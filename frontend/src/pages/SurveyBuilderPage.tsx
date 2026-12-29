import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Check,
  Eye,
  Plus,
  QrCode,
  Rocket,
  Save,
  Sparkles,
  Star,
  Trash2,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { PageHeader, Skeleton, StatusBadge, TrackBadge } from '../components/ui/Badges';
import { ShareQRModal } from '../components/ui/ShareQRModal';
import type { Question, QuestionType, SurveyDetail, SurveySummary } from '../types';

const QUESTION_TYPES: Array<{ value: QuestionType; label: string }> = [
  { value: 'rating', label: 'Star / Likert Rating (1–5)' },
  { value: 'nps', label: 'NPS Score (0–10)' },
  { value: 'single_choice', label: 'Single Choice' },
  { value: 'multi_choice', label: 'Multiple Choice' },
  { value: 'short_text', label: 'Short Text' },
  { value: 'long_text', label: 'Long Text' },
  { value: 'yes_no', label: 'Yes / No' },
];

const CATEGORIES = [
  'Track',
  'Overall',
  'Instructor Clarity',
  'Hands-on Labs',
  'Pacing',
  'Tools & Setup',
  'Content Depth',
  'NPS',
  'Highlights',
  'Readiness',
  'Qualitative Positive',
  'Qualitative Improvement',
  'General',
];

export function SurveyBuilderPage() {
  const { id } = useParams();
  const isNew = !id;
  const navigate = useNavigate();

  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [previewMode, setPreviewMode] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');
  const [error, setError] = useState('');

  const [surveyMeta, setSurveyMeta] = useState<SurveySummary | null>(null);
  const [title, setTitle] = useState('');
  const [slug, setSlug] = useState('');
  const [description, setDescription] = useState('');
  const [welcomeMessage, setWelcomeMessage] = useState(
    'Thanks for joining the SDC Vibe Coding & Vibe Analysis Bootcamp! This quick survey takes under 2 minutes.'
  );
  const [thankYouMessage, setThankYouMessage] = useState(
    'Thank you for sharing your feedback! It helps us make the next SDC cohort even better.'
  );
  const [track, setTrack] = useState('Both');
  const [cohort, setCohort] = useState('Cohort 4');
  const [isAnonymous, setIsAnonymous] = useState(true);
  const [preventDuplicates, setPreventDuplicates] = useState(true);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [showQR, setShowQR] = useState(false);

  useEffect(() => {
    if (isNew) return;
    setLoading(true);
    apiRequest<SurveyDetail>(`/api/surveys/${id}`)
      .then((s) => {
        setSurveyMeta(s);
        setTitle(s.title);
        setSlug(s.slug);
        setDescription(s.description);
        setWelcomeMessage(s.welcome_message);
        setThankYouMessage(s.thank_you_message);
        setTrack(s.track);
        setCohort(s.cohort);
        setIsAnonymous(s.is_anonymous);
        setPreventDuplicates(s.prevent_duplicates);
        setQuestions(s.questions);
      })
      .catch((err) => setError(err?.message || 'Survey not found.'))
      .finally(() => setLoading(false));
  }, [id, isNew]);

  const loadDefaultTemplate = async () => {
    setError('');
    try {
      const tpl = await apiRequest<{
        title: string;
        description: string;
        welcome_message: string;
        thank_you_message: string;
        questions: Question[];
      }>('/api/surveys/template/default');
      if (!title.trim()) setTitle(tpl.title);
      if (!description.trim()) setDescription(tpl.description);
      setWelcomeMessage(tpl.welcome_message);
      setThankYouMessage(tpl.thank_you_message);
      setQuestions(tpl.questions.map((q, idx) => ({ ...q, sort_order: idx })));
    } catch (err: any) {
      setError(err?.message || 'Failed to load default template.');
    }
  };

  const addQuestion = (type: QuestionType = 'rating') => {
    const newQ: Question = {
      type,
      category: type === 'nps' ? 'NPS' : type === 'long_text' ? 'Qualitative Improvement' : 'General',
      prompt: '',
      helper_text: '',
      required: type === 'rating' || type === 'nps',
      sort_order: questions.length,
      options:
        type === 'single_choice' || type === 'multi_choice'
          ? { choices: ['Option 1', 'Option 2'] }
          : type === 'rating'
          ? { min: 1, max: 5, minLabel: 'Low', maxLabel: 'High' }
          : type === 'nps'
          ? { min: 0, max: 10 }
          : null,
    };
    setQuestions((prev) => [...prev, newQ]);
  };

  const updateQuestion = (index: number, patch: Partial<Question>) => {
    setQuestions((prev) =>
      prev.map((q, i) => {
        if (i !== index) return q;
        const next = { ...q, ...patch };
        if (patch.type && patch.type !== q.type) {
          if (patch.type === 'single_choice' || patch.type === 'multi_choice') {
            next.options = { choices: q.options?.choices?.length ? q.options.choices : ['Option 1', 'Option 2'] };
          } else if (patch.type === 'rating') {
            next.options = { min: 1, max: 5, minLabel: 'Low', maxLabel: 'High' };
          } else if (patch.type === 'nps') {
            next.options = { min: 0, max: 10 };
          } else {
            next.options = null;
          }
        }
        return next;
      })
    );
  };

  const moveQuestion = (index: number, dir: -1 | 1) => {
    const target = index + dir;
    if (target < 0 || target >= questions.length) return;
    setQuestions((prev) => {
      const next = [...prev];
      const [item] = next.splice(index, 1);
      next.splice(target, 0, item);
      return next.map((q, i) => ({ ...q, sort_order: i }));
    });
  };

  const removeQuestion = (index: number) => {
    setQuestions((prev) => prev.filter((_, i) => i !== index).map((q, i) => ({ ...q, sort_order: i })));
  };

  const handleSave = async (publishAfter = false) => {
    setError('');
    setSavedMsg('');
    if (title.trim().length < 3) {
      setError('Please enter a survey title (at least 3 characters).');
      return;
    }
    const invalidQ = questions.find((q) => !q.prompt || q.prompt.trim().length < 2);
    if (invalidQ) {
      setError('Every question needs a prompt before saving.');
      return;
    }
    setSaving(true);
    try {
      const payload = {
        title: title.trim(),
        slug: slug.trim() || undefined,
        description,
        welcome_message: welcomeMessage,
        thank_you_message: thankYouMessage,
        track,
        cohort,
        is_anonymous: isAnonymous,
        prevent_duplicates: preventDuplicates,
        questions: questions.map((q, idx) => ({
          id: q.id,
          type: q.type,
          category: q.category || 'General',
          prompt: q.prompt.trim(),
          helper_text: q.helper_text || '',
          options: q.options ?? null,
          required: q.required,
          sort_order: idx,
        })),
      };

      let saved: SurveyDetail;
      if (isNew) {
        saved = await apiRequest<SurveyDetail>('/api/surveys', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      } else {
        saved = await apiRequest<SurveyDetail>(`/api/surveys/${id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
      }

      if (publishAfter) {
        saved = await apiRequest<SurveyDetail>(`/api/surveys/${saved.id}/publish`, { method: 'POST' });
      }

      setSurveyMeta(saved);
      setSlug(saved.slug);
      setQuestions(saved.questions);
      setSavedMsg(publishAfter ? 'Survey published and ready to share!' : 'Survey saved successfully.');
      setTimeout(() => setSavedMsg(''), 3000);
      if (isNew) {
        navigate(`/admin/surveys/${saved.id}/edit`, { replace: true });
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to save survey.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-72" />
        <Skeleton className="h-48" />
        <Skeleton className="h-64" />
      </div>
    );
  }

  return (
    <div>
      <Link
        to="/admin/surveys"
        className="mb-3 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800"
      >
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Surveys
      </Link>

      <PageHeader
        title={isNew ? 'Create Survey' : 'Edit Survey'}
        subtitle={
          surveyMeta
            ? `Status: ${surveyMeta.status} · ${surveyMeta.response_count} responses collected`
            : 'Design your survey from scratch or start with the SDC Bootcamp template.'
        }
        actions={
          <>
            {surveyMeta && (
              <button onClick={() => setShowQR(true)} className="btn-secondary">
                <QrCode className="h-4 w-4" /> Share &amp; QR
              </button>
            )}
            <button onClick={() => setPreviewMode((p) => !p)} className="btn-secondary">
              <Eye className="h-4 w-4" /> {previewMode ? 'Back to Editor' : 'Live Preview'}
            </button>
            <button disabled={saving} onClick={() => handleSave(false)} className="btn-secondary">
              <Save className="h-4 w-4" /> {saving ? 'Saving...' : 'Save Draft'}
            </button>
            <button disabled={saving} onClick={() => handleSave(true)} className="btn-primary">
              <Rocket className="h-4 w-4" /> Save &amp; Publish
            </button>
          </>
        }
      />

      {error && (
        <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {savedMsg && (
        <div className="mb-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700">
          <Check className="h-4 w-4" /> {savedMsg}
        </div>
      )}

      {previewMode ? (
        /* Live Preview of guest form */
        <div className="mx-auto max-w-2xl rounded-3xl border border-slate-200 bg-white p-6 shadow-soft sm:p-8">
          <div className="mb-2 flex items-center gap-2">
            <TrackBadge track={track} />
            <span className="text-xs font-medium text-slate-400">{cohort}</span>
            <span className="ml-auto rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand-700">
              Preview Mode
            </span>
          </div>
          <h2 className="text-2xl font-extrabold text-slate-900">{title || 'Untitled Survey'}</h2>
          <p className="mt-2 text-sm text-slate-600">{welcomeMessage || description}</p>

          <div className="mt-6 space-y-6 border-t border-slate-100 pt-6">
            {questions.map((q, idx) => (
              <div key={idx} className="rounded-2xl border border-slate-200/80 p-4">
                <div className="flex items-start gap-2">
                  <span className="text-xs font-bold text-slate-400">{idx + 1}.</span>
                  <div className="flex-1">
                    <div className="text-sm font-semibold text-slate-900">
                      {q.prompt || 'Question prompt'}
                      {q.required && <span className="ml-1 text-rose-500">*</span>}
                    </div>
                    {q.helper_text && <p className="mt-0.5 text-xs text-slate-500">{q.helper_text}</p>}

                    <div className="mt-3">
                      {q.type === 'rating' && (
                        <div className="flex items-center gap-2">
                          {[1, 2, 3, 4, 5].map((n) => (
                            <div
                              key={n}
                              className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 text-slate-300"
                            >
                              <Star className="h-5 w-5" />
                            </div>
                          ))}
                        </div>
                      )}
                      {q.type === 'nps' && (
                        <div className="grid grid-cols-11 gap-1">
                          {Array.from({ length: 11 }).map((_, n) => (
                            <div
                              key={n}
                              className="rounded-lg border border-slate-200 py-2 text-center text-xs font-semibold text-slate-600"
                            >
                              {n}
                            </div>
                          ))}
                        </div>
                      )}
                      {(q.type === 'single_choice' || q.type === 'multi_choice') && (
                        <div className="space-y-1.5">
                          {(q.options?.choices || []).map((c, ci) => (
                            <div
                              key={ci}
                              className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-700"
                            >
                              <span
                                className={`h-3.5 w-3.5 border border-slate-300 ${
                                  q.type === 'single_choice' ? 'rounded-full' : 'rounded'
                                }`}
                              />
                              {c}
                            </div>
                          ))}
                        </div>
                      )}
                      {q.type === 'yes_no' && (
                        <div className="flex gap-2">
                          <span className="rounded-xl border border-slate-200 px-5 py-2 text-xs font-medium text-slate-600">
                            Yes
                          </span>
                          <span className="rounded-xl border border-slate-200 px-5 py-2 text-xs font-medium text-slate-600">
                            No
                          </span>
                        </div>
                      )}
                      {q.type === 'short_text' && (
                        <input disabled placeholder="Short answer..." className="input bg-slate-50" />
                      )}
                      {q.type === 'long_text' && (
                        <textarea
                          disabled
                          rows={2}
                          placeholder={q.options?.placeholder || 'Share your thoughts...'}
                          className="input bg-slate-50"
                        />
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Metadata */}
          <div className="space-y-5 lg:col-span-4">
            <div className="card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Survey Settings</h2>
                {surveyMeta && <StatusBadge status={surveyMeta.status} />}
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Title *</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="input"
                  placeholder="e.g., Cohort 4 Feedback Survey"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Public Slug (optional)
                </label>
                <div className="flex items-center rounded-xl border border-slate-200 bg-slate-50 px-3">
                  <span className="text-xs font-mono text-slate-400">/s/</span>
                  <input
                    value={slug}
                    onChange={(e) => setSlug(e.target.value)}
                    className="w-full bg-transparent py-2.5 pl-1 font-mono text-xs text-slate-900 focus:outline-none"
                    placeholder="auto-generated"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Track</label>
                  <select value={track} onChange={(e) => setTrack(e.target.value)} className="input py-2">
                    <option value="Both">Both</option>
                    <option value="Vibe Coding">Vibe Coding</option>
                    <option value="Vibe Analysis">Vibe Analysis</option>
                    <option value="General">General</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Cohort</label>
                  <input
                    value={cohort}
                    onChange={(e) => setCohort(e.target.value)}
                    className="input py-2"
                    placeholder="Cohort 4"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Description</label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="input"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Welcome Message
                </label>
                <textarea
                  rows={2}
                  value={welcomeMessage}
                  onChange={(e) => setWelcomeMessage(e.target.value)}
                  className="input"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Thank-You Message
                </label>
                <textarea
                  rows={2}
                  value={thankYouMessage}
                  onChange={(e) => setThankYouMessage(e.target.value)}
                  className="input"
                />
              </div>

              <div className="space-y-2 border-t border-slate-100 pt-3">
                <label className="flex cursor-pointer items-center gap-2.5 text-xs font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={isAnonymous}
                    onChange={(e) => setIsAnonymous(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-brand-600"
                  />
                  Anonymous submissions by default
                </label>
                <label className="flex cursor-pointer items-center gap-2.5 text-xs font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={preventDuplicates}
                    onChange={(e) => setPreventDuplicates(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-brand-600"
                  />
                  Prevent duplicate browser submissions
                </label>
              </div>
            </div>

            <div className="card bg-gradient-to-br from-brand-50 to-analysis-50 p-5">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Sparkles className="h-4 w-4 text-brand-600" />
                SDC Bootcamp Template
              </div>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                Load the recommended 12-question feedback template pre-tagged for ML driver analysis,
                NPS, track comparison, and qualitative themes.
              </p>
              <button onClick={loadDefaultTemplate} className="btn-secondary mt-3 w-full text-xs">
                Load SDC Template
              </button>
            </div>
          </div>

          {/* Right: Question Builder */}
          <div className="space-y-4 lg:col-span-8">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">
                Questions ({questions.length})
              </h2>
              <button onClick={() => addQuestion('rating')} className="btn-secondary py-1.5 text-xs">
                <Plus className="h-3.5 w-3.5" /> Add Question
              </button>
            </div>

            {questions.length === 0 ? (
              <div className="card border-dashed p-10 text-center">
                <p className="text-sm font-medium text-slate-700">No questions added yet.</p>
                <p className="mt-1 text-xs text-slate-500">
                  Start quickly with the SDC Bootcamp template or add your own custom questions.
                </p>
                <div className="mt-4 flex justify-center gap-2">
                  <button onClick={loadDefaultTemplate} className="btn-primary text-xs">
                    <Sparkles className="h-3.5 w-3.5" /> Use SDC Template
                  </button>
                  <button onClick={() => addQuestion('rating')} className="btn-secondary text-xs">
                    <Plus className="h-3.5 w-3.5" /> Blank Question
                  </button>
                </div>
              </div>
            ) : (
              questions.map((q, idx) => (
                <div key={q.id || `new-${idx}`} className="card p-4 sm:p-5">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-slate-100 text-xs font-bold text-slate-600">
                        {idx + 1}
                      </span>
                      <select
                        value={q.type}
                        onChange={(e) => updateQuestion(idx, { type: e.target.value as QuestionType })}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                      >
                        {QUESTION_TYPES.map((t) => (
                          <option key={t.value} value={t.value}>
                            {t.label}
                          </option>
                        ))}
                      </select>
                      <select
                        value={q.category}
                        onChange={(e) => updateQuestion(idx, { category: e.target.value })}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600"
                      >
                        {CATEGORIES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="flex items-center gap-1">
                      <button
                        disabled={idx === 0}
                        onClick={() => moveQuestion(idx, -1)}
                        title="Move up"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30"
                      >
                        <ArrowUp className="h-4 w-4" />
                      </button>
                      <button
                        disabled={idx === questions.length - 1}
                        onClick={() => moveQuestion(idx, 1)}
                        title="Move down"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30"
                      >
                        <ArrowDown className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => removeQuestion(idx)}
                        title="Remove question"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>

                  <div className="space-y-2.5">
                    <input
                      value={q.prompt}
                      onChange={(e) => updateQuestion(idx, { prompt: e.target.value })}
                      className="input font-medium"
                      placeholder="Enter question prompt..."
                    />
                    <input
                      value={q.helper_text}
                      onChange={(e) => updateQuestion(idx, { helper_text: e.target.value })}
                      className="input py-2 text-xs"
                      placeholder="Optional helper text shown beneath the prompt"
                    />

                    {(q.type === 'single_choice' || q.type === 'multi_choice') && (
                      <div>
                        <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                          Choices (one per line)
                        </label>
                        <textarea
                          rows={3}
                          value={(q.options?.choices || []).join('\n')}
                          onChange={(e) =>
                            updateQuestion(idx, {
                              options: {
                                ...q.options,
                                choices: e.target.value.split('\n').filter((line) => line.length > 0),
                              },
                            })
                          }
                          className="input py-2 text-xs"
                        />
                      </div>
                    )}

                    <div className="flex items-center justify-between pt-1">
                      <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-600">
                        <input
                          type="checkbox"
                          checked={q.required}
                          onChange={(e) => updateQuestion(idx, { required: e.target.checked })}
                          className="h-4 w-4 rounded border-slate-300 text-brand-600"
                        />
                        Required
                      </label>
                    </div>
                  </div>
                </div>
              ))
            )}

            <button
              onClick={() => addQuestion('long_text')}
              className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-slate-300 py-3.5 text-xs font-semibold text-slate-500 transition hover:border-brand-400 hover:bg-brand-50/40 hover:text-brand-700"
            >
              <Plus className="h-4 w-4" /> Add another question
            </button>
          </div>
        </div>
      )}

      {showQR && surveyMeta && <ShareQRModal survey={surveyMeta} onClose={() => setShowQR(false)} />}
    </div>
  );
}
