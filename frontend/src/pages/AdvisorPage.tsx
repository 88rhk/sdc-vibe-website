import React, { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Clock,
  Layers,
  Play,
  Quote,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { apiRequest, buildQuery, formatDate } from '../lib/api';
import { useAuth } from '../lib/auth';
import {
  EmptyState,
  PageHeader,
  PriorityBadge,
  Skeleton,
  StatusBadge,
  TrackBadge,
} from '../components/ui/Badges';
import type { InsightStatus, MLCluster, MLDriver, MLInsight, MLRun, SurveySummary } from '../types';

const STATUS_OPTIONS: InsightStatus[] = ['open', 'planned', 'resolved', 'dismissed'];

export function AdvisorPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [surveys, setSurveys] = useState<SurveySummary[]>([]);
  const [surveyId, setSurveyId] = useState('all');
  const [priorityFilter, setPriorityFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const [run, setRun] = useState<MLRun | null>(null);
  const [insights, setInsights] = useState<MLInsight[]>([]);
  const [drivers, setDrivers] = useState<MLDriver[]>([]);
  const [clusters, setClusters] = useState<MLCluster[]>([]);
  const [history, setHistory] = useState<MLRun[]>([]);
  const [activeTab, setActiveTab] = useState<'advice' | 'drivers' | 'clusters' | 'quality'>('advice');

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<SurveySummary[]>('/api/surveys').then(setSurveys).catch(() => {});
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const qsScope = buildQuery({ survey_id: surveyId === 'all' ? 'all' : surveyId });
      const qsIns = buildQuery({
        survey_id: surveyId === 'all' ? 'all' : surveyId,
        priority: priorityFilter,
        status: statusFilter,
      });
      const [driverRes, insRes, runsRes] = await Promise.all([
        apiRequest<{ run: MLRun | null; drivers: MLDriver[]; clusters: MLCluster[] }>(
          `/api/ml/drivers${qsScope}`
        ),
        apiRequest<{ insights: MLInsight[] }>(`/api/ml/insights${qsIns}`),
        apiRequest<{ runs: MLRun[] }>(`/api/ml/runs${qsScope}&limit=6`.replace('?&', '?')),
      ]);
      setRun(driverRes.run);
      setDrivers(driverRes.drivers || []);
      setClusters(driverRes.clusters || []);
      setInsights(insRes.insights || []);
      setHistory(runsRes.runs || []);
    } catch (err: any) {
      setError(err?.message || 'Failed to load ML advisor data.');
    } finally {
      setLoading(false);
    }
  }, [surveyId, priorityFilter, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRunAnalysis = async () => {
    setRunning(true);
    setError('');
    try {
      await apiRequest('/api/ml/analyze', {
        method: 'POST',
        body: JSON.stringify({ survey_id: surveyId }),
      });
      await loadData();
    } catch (err: any) {
      setError(err?.message || 'ML analysis run failed.');
    } finally {
      setRunning(false);
    }
  };

  const updateInsightStatus = async (ins: MLInsight, nextStatus: InsightStatus) => {
    try {
      const updated = await apiRequest<MLInsight>(`/api/ml/insights/${ins.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      });
      setInsights((prev) => prev.map((x) => (x.id === ins.id ? updated : x)));
    } catch (err: any) {
      setError(err?.message || 'Could not update insight status.');
    }
  };

  const regComp = run?.metrics?.driver_model?.regression_comparison;
  const clfComp = run?.metrics?.driver_model?.classification_promoter;
  const sliceErrs = run?.metrics?.driver_model?.slice_error_by_track || [];

  return (
    <div>
      <PageHeader
        title="ML Advisor Hub"
        subtitle="Evidence-backed recommendations generated from sentiment NLP, theme clustering, anomaly detection, and supervised driver models."
        actions={
          <>
            <select
              value={surveyId}
              onChange={(e) => setSurveyId(e.target.value)}
              className="input w-auto py-2"
            >
              <option value="all">Scope: All Surveys</option>
              {surveys.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title}
                </option>
              ))}
            </select>
            {isAdmin && (
              <button disabled={running} onClick={handleRunAnalysis} className="btn-primary">
                <Play className={`h-4 w-4 ${running ? 'animate-pulse' : ''}`} />
                {running ? 'Running Pipeline...' : 'Re-run ML Analysis'}
              </button>
            )}
          </>
        }
      />

      {error && (
        <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Latest Run Status Banner */}
      {run && (
        <div className="card mb-6 flex flex-wrap items-center gap-4 p-4 sm:px-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-analysis-600 text-white">
            <Brain className="h-5 w-5" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-bold text-slate-900">
                Latest Run: {run.model_version}
              </span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${
                  run.mode === 'full'
                    ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                    : 'bg-amber-50 text-amber-700 ring-amber-200'
                }`}
              >
                {run.mode === 'full' ? 'Full ML Mode' : 'Cold-Start Mode (n < 30)'}
              </span>
            </div>
            <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" /> {formatDate(run.completed_at, true)}
              </span>
              <span>n = {run.sample_size} responses</span>
              {run.metrics?.clustering?.silhouette_score != null && (
                <span>Silhouette = {run.metrics.clustering.silhouette_score.toFixed(3)}</span>
              )}
              {run.metrics?.driver_model?.split_strategy && (
                <span>Split: {run.metrics.driver_model.split_strategy}</span>
              )}
            </div>
          </div>

          {run.anomalies && run.anomalies.length > 0 && (
            <div className="flex items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800">
              <AlertTriangle className="h-4 w-4" />
              {run.anomalies.length} anomal{run.anomalies.length === 1 ? 'y' : 'ies'} flagged
            </div>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="mb-5 flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { id: 'advice', label: `Recommendations (${insights.length})` },
          { id: 'drivers', label: 'Key Drivers & Model Metrics' },
          { id: 'clusters', label: `Theme Clusters (${clusters.length})` },
          { id: 'quality', label: 'Data Quality & Run History' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === tab.id
                ? 'bg-slate-900 text-white shadow-sm'
                : 'bg-white text-slate-600 ring-1 ring-inset ring-slate-200 hover:bg-slate-50'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
        </div>
      ) : !run ? (
        <EmptyState
          icon={<Sparkles className="h-6 w-6" />}
          title="No ML analysis run for this scope yet"
          description="Trigger an analysis run to generate prioritized suggestions, satisfaction drivers, and feedback theme clusters."
          action={
            isAdmin && (
              <button disabled={running} onClick={handleRunAnalysis} className="btn-primary">
                <Play className="h-4 w-4" /> Run ML Pipeline
              </button>
            )
          }
        />
      ) : activeTab === 'advice' ? (
        <div>
          <div className="mb-4 flex flex-wrap items-center gap-3">
            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="input w-auto py-2 text-xs"
            >
              <option value="all">All Priorities</option>
              <option value="high">High Priority</option>
              <option value="medium">Medium Priority</option>
              <option value="low">Low Priority</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="input w-auto py-2 text-xs"
            >
              <option value="all">All Statuses</option>
              {STATUS_OPTIONS.map((st) => (
                <option key={st} value={st} className="capitalize">
                  {st}
                </option>
              ))}
            </select>
          </div>

          {insights.length === 0 ? (
            <EmptyState
              icon={<CheckCircle2 className="h-6 w-6" />}
              title="No matching recommendations"
              description="Adjust your priority/status filter or re-run the analysis after new responses arrive."
            />
          ) : (
            <div className="space-y-4">
              {insights.map((ins) => (
                <div key={ins.id} className="card p-5 sm:p-6">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0 flex-1">
                      <div className="mb-2 flex flex-wrap items-center gap-2">
                        <PriorityBadge priority={ins.priority} />
                        <TrackBadge track={ins.track} />
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                          {ins.category}
                        </span>
                        <span className="rounded-full bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium capitalize text-slate-500 ring-1 ring-inset ring-slate-200">
                          Signal: {ins.source}
                        </span>
                        {ins.is_preliminary && (
                          <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700 ring-1 ring-inset ring-amber-200">
                            Low sample size — preliminary insight
                          </span>
                        )}
                      </div>
                      <h3 className="text-base font-bold text-slate-900">{ins.title}</h3>
                      <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                        {ins.suggestion}
                      </p>
                    </div>

                    <div className="flex shrink-0 flex-col items-start gap-2 sm:items-end">
                      {ins.evidence?.metric_value && (
                        <div className="rounded-xl bg-slate-50 px-3 py-1.5 text-right">
                          <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                            {ins.evidence.metric_label || 'Metric'}
                          </div>
                          <div className="text-sm font-bold tabular-nums text-slate-900">
                            {ins.evidence.metric_value}
                          </div>
                        </div>
                      )}
                      <div className="text-xs text-slate-500 tabular-nums">
                        Confidence: <strong className="text-slate-800">{Math.round(ins.confidence * 100)}%</strong>
                      </div>
                    </div>
                  </div>

                  {/* Evidence quotes */}
                  {ins.evidence?.sample_quotes && ins.evidence.sample_quotes.length > 0 && (
                    <div className="mt-4 rounded-xl bg-slate-50 p-3.5">
                      <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        <Quote className="h-3.5 w-3.5" /> Anonymized Supporting Evidence
                      </div>
                      <ul className="space-y-1.5">
                        {ins.evidence.sample_quotes.map((q, qi) => (
                          <li key={qi} className="text-xs italic text-slate-700">
                            &ldquo;{q}&rdquo;
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Workflow status bar */}
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3.5">
                    <div className="flex items-center gap-2 text-xs text-slate-500">
                      <span>Status:</span>
                      <StatusBadge status={ins.status} />
                    </div>
                    {isAdmin && (
                      <div className="flex flex-wrap gap-1.5">
                        {STATUS_OPTIONS.map((st) => (
                          <button
                            key={st}
                            onClick={() => updateInsightStatus(ins, st)}
                            className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition ${
                              ins.status === st
                                ? 'bg-brand-600 text-white'
                                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : activeTab === 'drivers' ? (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card p-5">
              <h2 className="text-sm font-bold text-slate-900">Key Satisfaction Drivers</h2>
              <p className="mb-4 text-xs text-slate-500">
                Normalized feature importance predicting Overall Rating (leakage-safe hold-out fit)
              </p>
              <div className="h-72">
                {drivers.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={drivers} layout="vertical" margin={{ top: 4, right: 16, left: 16, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                      <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} />
                      <YAxis type="category" dataKey="label" width={118} tick={{ fontSize: 11, fill: '#334155' }} />
                      <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: '12px' }} />
                      <Bar dataKey="importance" name="Importance" radius={[0, 8, 8, 0]}>
                        {drivers.map((d) => (
                          <Cell
                            key={d.feature}
                            fill={(d.avg_score ?? 5) < 3.5 ? '#e11d48' : (d.avg_score ?? 5) < 4 ? '#f59e0b' : '#4f46e5'}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-slate-400">
                    Insufficient rated responses for driver analysis.
                  </div>
                )}
              </div>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-bold text-slate-900">Model Comparison &amp; Validation</h2>
              <p className="mb-4 text-xs text-slate-500">
                Benchmarking candidate models against simple baselines
              </p>

              {regComp ? (
                <div className="space-y-4">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="py-2">Regression Model</th>
                          <th className="py-2">MAE</th>
                          <th className="py-2">RMSE</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 tabular-nums">
                        {Object.entries(regComp).map(([name, m]) => {
                          const isSelected = run.metrics?.driver_model?.selected_regression_model === name;
                          return (
                            <tr key={name} className={isSelected ? 'bg-brand-50/50 font-semibold' : ''}>
                              <td className="py-2.5">
                                {name.replace(/_/g, ' ')}{' '}
                                {isSelected && (
                                  <span className="ml-1.5 rounded bg-brand-600 px-1.5 py-0.5 text-[10px] text-white">
                                    selected
                                  </span>
                                )}
                              </td>
                              <td className="py-2.5">{m.mae.toFixed(3)}</td>
                              <td className="py-2.5">{m.rmse.toFixed(3)}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  {clfComp && Object.keys(clfComp).length > 0 && (
                    <div className="overflow-x-auto border-t border-slate-100 pt-3">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-200 text-slate-500">
                            <th className="py-2">NPS Promoter Classifier</th>
                            <th className="py-2">F1 (macro)</th>
                            <th className="py-2">PR-AUC</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 tabular-nums">
                          {Object.entries(clfComp).map(([name, m]) => (
                            <tr key={name}>
                              <td className="py-2.5">{name.replace(/_/g, ' ')}</td>
                              <td className="py-2.5">{m.f1_macro.toFixed(3)}</td>
                              <td className="py-2.5">{m.pr_auc != null ? m.pr_auc.toFixed(3) : '—'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {sliceErrs.length > 0 && (
                    <div className="border-t border-slate-100 pt-3">
                      <div className="mb-2 text-[11px] font-bold uppercase tracking-wide text-slate-500">
                        Slice Error by Track (Hold-Out Test Set)
                      </div>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                        {sliceErrs.map((se) => (
                          <div key={se.track} className="rounded-xl bg-slate-50 p-3 text-xs">
                            <TrackBadge track={se.track} />
                            <div className="mt-2 font-bold tabular-nums text-slate-900">
                              MAE {se.mae.toFixed(3)}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              RMSE {se.rmse.toFixed(3)} · n={se.test_count}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800">
                  {run.metrics?.driver_model?.reason ||
                    'Cold-start mode active. Collect at least 25 rated responses for supervised hold-out modeling.'}
                </div>
              )}
            </div>
          </div>

          {/* Driver breakdown table */}
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-slate-500 uppercase tracking-wide">
                    <th className="px-4 py-3">Driver Category</th>
                    <th className="px-4 py-3">Avg Rating</th>
                    <th className="px-4 py-3">Correlation</th>
                    <th className="px-4 py-3">Importance</th>
                    <th className="px-4 py-3">Impact Gap</th>
                    <th className="px-4 py-3">Missing %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {drivers.map((d) => (
                    <tr key={d.feature}>
                      <td className="px-4 py-3 font-semibold text-slate-900">{d.label}</td>
                      <td className="px-4 py-3">{d.avg_score?.toFixed(2) ?? '—'} / 5</td>
                      <td className="px-4 py-3">{d.correlation?.toFixed(3) ?? '—'}</td>
                      <td className="px-4 py-3 font-semibold">{d.importance.toFixed(3)}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-full px-2 py-0.5 font-semibold ${
                            d.impact_gap >= 0.3
                              ? 'bg-rose-50 text-rose-700'
                              : d.impact_gap >= 0.15
                              ? 'bg-amber-50 text-amber-700'
                              : 'bg-emerald-50 text-emerald-700'
                          }`}
                        >
                          {d.impact_gap.toFixed(3)}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-500">{d.missing_pct.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : activeTab === 'clusters' ? (
        clusters.length === 0 ? (
          <EmptyState
            icon={<Layers className="h-6 w-6" />}
            title="No theme clusters yet"
            description={
              run.metrics?.clustering?.note ||
              'Add at least 8 substantive qualitative comments so TF-IDF + KMeans can discover recurring feedback themes.'
            }
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {clusters.map((cl) => (
              <div key={cl.cluster_id} className="card p-5">
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <TrackBadge track={cl.dominant_track} />
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                    {cl.size} comments ({cl.share_pct}%)
                  </span>
                  <span
                    className={`ml-auto rounded-full px-2.5 py-0.5 text-xs font-bold tabular-nums ${
                      cl.avg_sentiment <= -0.1
                        ? 'bg-rose-50 text-rose-700'
                        : cl.avg_sentiment >= 0.12
                        ? 'bg-emerald-50 text-emerald-700'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    Sentiment {cl.avg_sentiment > 0 ? '+' : ''}
                    {cl.avg_sentiment.toFixed(2)}
                  </span>
                </div>
                <h3 className="text-sm font-bold text-slate-900">{cl.label}</h3>
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {cl.keywords.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-md bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
                <div className="mt-3.5 space-y-1.5 rounded-xl bg-slate-50 p-3">
                  {cl.sample_quotes.map((q, i) => (
                    <p key={i} className="text-xs italic text-slate-600">
                      &ldquo;{q}&rdquo;
                    </p>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="card p-5">
            <div className="mb-3 flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-emerald-600" />
              <h2 className="text-sm font-bold text-slate-900">Data Quality Audit</h2>
            </div>
            <p className="mb-4 text-xs text-slate-500">{run.data_quality?.handling_notes}</p>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-slate-500">Total Analyzed Rows</div>
                <div className="mt-1 text-xl font-extrabold tabular-nums text-slate-900">
                  {run.data_quality?.total_rows ?? 0}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-slate-500">Rows With Text</div>
                <div className="mt-1 text-xl font-extrabold tabular-nums text-slate-900">
                  {run.data_quality?.rows_with_text ?? 0}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-slate-500">Invalid Numeric Values</div>
                <div className="mt-1 text-xl font-extrabold tabular-nums text-slate-900">
                  {run.data_quality?.invalid_numeric_values ?? 0}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="text-slate-500">Split Strategy</div>
                <div className="mt-1 text-base font-bold capitalize text-brand-700">
                  {run.data_quality?.split_strategy ?? 'none'}
                </div>
              </div>
            </div>

            {run.data_quality?.missing_percentages && (
              <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
                <div className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                  Missingness Rate per Field
                </div>
                {Object.entries(run.data_quality.missing_percentages).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-2 text-xs">
                    <span className="w-36 truncate text-slate-600">{k.replace(/_/g, ' ')}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full rounded-full bg-amber-500" style={{ width: `${Math.min(100, v)}%` }} />
                    </div>
                    <span className="w-10 text-right font-semibold tabular-nums text-slate-700">
                      {v.toFixed(1)}%
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card p-5">
            <h2 className="mb-3 text-sm font-bold text-slate-900">Recent Analysis Run History</h2>
            <div className="divide-y divide-slate-100">
              {history.map((h) => (
                <div key={h.id} className="flex items-center justify-between py-3 text-xs">
                  <div>
                    <div className="font-semibold text-slate-900">
                      {formatDate(h.completed_at, true)}
                    </div>
                    <div className="mt-0.5 text-slate-500">
                      {h.model_version} · {h.mode} · n={h.sample_size}
                    </div>
                  </div>
                  <StatusBadge status={h.status === 'completed' ? 'resolved' : h.status} />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
