export type QuestionType =
  | 'rating'
  | 'nps'
  | 'single_choice'
  | 'multi_choice'
  | 'short_text'
  | 'long_text'
  | 'yes_no';

export type SurveyStatus = 'draft' | 'active' | 'closed';
export type InsightStatus = 'open' | 'planned' | 'resolved' | 'dismissed';

export interface User {
  id: string;
  email: string;
  name: string;
  role: 'admin' | 'viewer' | string;
  created_at: string;
}

export interface Question {
  id?: string;
  survey_id?: string;
  type: QuestionType;
  category: string;
  prompt: string;
  helper_text: string;
  options?: {
    choices?: string[];
    min?: number;
    max?: number;
    minLabel?: string;
    maxLabel?: string;
    placeholder?: string;
  } | null;
  required: boolean;
  sort_order: number;
  is_archived?: boolean;
}

export interface SurveySummary {
  id: string;
  title: string;
  slug: string;
  description: string;
  track: string;
  cohort: string;
  status: SurveyStatus;
  is_anonymous: boolean;
  prevent_duplicates: boolean;
  max_responses: number | null;
  opens_at: string | null;
  closes_at: string | null;
  created_at: string;
  updated_at: string;
  question_count: number;
  response_count: number;
  avg_rating: number | null;
  nps_score: number | null;
}

export interface SurveyDetail extends SurveySummary {
  welcome_message: string;
  thank_you_message: string;
  questions: Question[];
}

export interface PublicSurvey {
  id: string;
  title: string;
  slug: string;
  description: string;
  welcome_message: string;
  thank_you_message: string;
  track: string;
  cohort: string;
  status: SurveyStatus;
  is_anonymous: boolean;
  prevent_duplicates: boolean;
  is_accepting_responses: boolean;
  unavailable_reason: string | null;
  questions: Question[];
}

export interface ResponseItem {
  id: string;
  survey_id: string;
  survey_title: string;
  track_selected: string;
  session_label: string;
  submitted_at: string;
  overall_rating: number | null;
  nps: number | null;
  ratings: Record<string, number>;
  text_positive: string;
  text_improvement: string;
  other_texts: string[];
  sentiment_label: 'positive' | 'neutral' | 'negative';
  sentiment_score: number;
  confidence: number;
  topics: string[];
  mismatch_flag: boolean;
  mismatch_reason: string | null;
  full_answers?: Array<{
    question_id: string;
    prompt: string;
    type: string;
    category: string;
    numeric_value: number | null;
    text_value: string | null;
    json_value: string[] | Record<string, unknown> | null;
  }>;
}

export interface DashboardSummary {
  total_responses: number;
  active_surveys: number;
  avg_rating: number;
  rating_delta: number;
  nps: {
    score: number;
    promoters: number;
    passives: number;
    detractors: number;
    total: number;
  };
  sentiment: {
    positive: number;
    neutral: number;
    negative: number;
    mismatches: number;
  };
  rating_distribution: Array<{ stars: number; label: string; count: number }>;
  tracks: Array<{ track: string; count: number }>;
  top_topics: Array<{ topic: string; count: number }>;
  open_high_insights: number;
  recent_comments: ResponseItem[];
  top_insights: Array<{
    id: string;
    title: string;
    category: string;
    track: string;
    priority: 'high' | 'medium' | 'low';
    confidence: number;
    is_preliminary: boolean;
    status: InsightStatus;
    suggestion: string;
  }>;
}

export interface DashboardTrends {
  points: Array<{
    date: string;
    responses: number;
    avg_rating: number | null;
    avg_sentiment: number;
  }>;
}

export interface DashboardBreakdown {
  categories: Array<{
    category: string;
    avg_score: number;
    count: number;
    vibe_coding: number | null;
    vibe_analysis: number | null;
    both: number | null;
  }>;
  highlights: Array<{ label: string; count: number }>;
  readiness_pct: number | null;
}

export interface MLDriver {
  feature: string;
  label: string;
  avg_score: number | null;
  correlation: number | null;
  importance: number;
  direction: string;
  impact_gap: number;
  missing_pct: number;
}

export interface MLCluster {
  cluster_id: number;
  label: string;
  dominant_topic: string;
  dominant_track: string;
  size: number;
  share_pct: number;
  keywords: string[];
  avg_sentiment: number;
  avg_rating: number | null;
  track_breakdown: Record<string, number>;
  sample_quotes: string[];
}

export interface MLAnomaly {
  type: string;
  scope: string;
  severity: 'high' | 'medium' | 'low';
  avg_rating: number;
  baseline_rating: number;
  delta: number;
  sample_size: number;
  message: string;
}

export interface MLRun {
  id: string;
  survey_id: string | null;
  model_version: string;
  sample_size: number;
  mode: 'full' | 'cold_start';
  status: string;
  metrics: {
    driver_model?: {
      status?: string;
      split_strategy?: string;
      train_size?: number;
      test_size?: number;
      selected_regression_model?: string;
      regression_comparison?: Record<string, { mae: number; rmse: number }>;
      classification_promoter?: Record<string, { f1_macro: number; pr_auc?: number }>;
      slice_error_by_track?: Array<{ track: string; test_count: number; mae: number; rmse: number }>;
      reason?: string;
    };
    clustering?: {
      chosen_k?: number;
      silhouette_score?: number | null;
      scores_by_k?: Record<string, number>;
      clustered_docs?: number;
      note?: string;
    };
    sentiment_summary?: {
      positive: number;
      neutral: number;
      negative: number;
      mismatches: number;
    };
    min_sample_threshold?: number;
  };
  drivers: MLDriver[];
  clusters: MLCluster[];
  anomalies: MLAnomaly[];
  data_quality: {
    total_rows?: number;
    invalid_numeric_values?: number;
    missing_percentages?: Record<string, number>;
    rows_with_text?: number;
    rows_with_overall_rating?: number;
    rows_with_nps?: number;
    distinct_days?: number;
    split_strategy?: string;
    handling_notes?: string;
  };
  started_at: string | null;
  completed_at: string | null;
}

export interface MLInsight {
  id: string;
  ml_run_id: string;
  survey_id: string | null;
  category: string;
  track: string;
  priority: 'high' | 'medium' | 'low';
  source: string;
  title: string;
  suggestion: string;
  evidence: {
    metric_label?: string;
    metric_value?: string;
    importance?: number;
    affected_count?: number;
    avg_sentiment?: number;
    avg_rating?: number;
    baseline_rating?: number;
    track_scores?: Record<string, number>;
    track_breakdown?: Record<string, number>;
    keywords?: string[];
    sample_quotes?: string[];
  };
  confidence: number;
  is_preliminary: boolean;
  status: InsightStatus;
  created_at: string | null;
}
