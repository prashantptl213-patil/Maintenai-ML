/**
 * Shapes of the JSON the FastAPI service returns.
 *
 * They mirror src/api/schemas.py (predictions) and src/pipeline.py (the
 * training report). Keeping them in one place means a renamed field breaks
 * the type-check rather than a page at runtime.
 */

export type RiskLevel = "low" | "elevated" | "high" | "critical";
export type ProductType = "L" | "M" | "H";

// --------------------------------------------------------------------------- //
// Predictions
// --------------------------------------------------------------------------- //

export interface Reading {
  type: ProductType;
  air: number;
  process: number;
  rpm: number;
  torque: number;
  wear: number;
}

export interface Driver {
  feature: string;
  label: string;
  value: number | string;
  reference: number | string;
  probability_change: number;
}

export interface FailureModeScore {
  code: string;
  name: string;
  probability: number;
  reliable: boolean;
}

export interface Prediction {
  probability: number;
  alert: boolean;
  threshold: number;
  risk_level: RiskLevel;
  recommendation: string;
  failure_modes: FailureModeScore[];
  out_of_range: string[];
  drivers?: Driver[] | null;
}

export type HistoryRow = Reading & Prediction & { timestamp: string };

export interface DriftFeature {
  feature: string;
  label: string;
  training_mean: number;
  recent_mean: number;
  standardized_mean_shift: number;
  share_out_of_range: number;
  flag: boolean;
}

export interface DriftReport {
  sample_count: number;
  minimum_samples: number;
  status: "insufficient samples" | "stable" | "drift suspected";
  flagged_features?: number;
  alert_rate?: number;
  features: DriftFeature[];
}

export interface ReadyInfo {
  ready: boolean;
  model: string;
  trained_at: string;
}

// --------------------------------------------------------------------------- //
// Training report
// --------------------------------------------------------------------------- //

export interface ConfusionMatrix {
  tn: number;
  fp: number;
  fn: number;
  tp: number;
}

export interface Metrics {
  pr_auc: number | null;
  roc_auc: number | null;
  precision: number;
  recall: number;
  f1: number;
  accuracy: number;
  brier: number;
  expected_cost: number;
  confusion_matrix: ConfusionMatrix;
}

interface StepBase {
  step: number;
  title: string;
  why: string;
  how: string[];
  findings: string[];
}

export interface CollectionStep extends StepBase {
  source: { name: string; publisher: string; url: string; licence: string; nature: string };
  file: { name: string; size_kb: number; sha256: string };
  rows: number;
  columns: number;
  data_dictionary: {
    column: string;
    dtype: string;
    role: "identifier" | "feature" | "target" | "leakage" | "unused";
    unique_values: number;
    missing: number;
    description: string;
  }[];
}

export interface CleaningStep extends StepBase {
  rows_in: number;
  rows_out: number;
  rows_removed: number;
  actions: { action: string; rows_affected: number; decision: string }[];
  outliers: {
    feature: string;
    outliers: number;
    share: number;
    failure_rate_in_outliers: number;
    failure_rate_overall: number;
  }[];
  label_audit: { failure_without_mode: number; mode_without_failure: number; mode_counts: Record<string, number> };
}

export interface FeatureStat {
  feature: string;
  label: string;
  mean_normal: number;
  mean_failure: number;
  effect_size: number;
}

export interface EdaStep extends StepBase {
  class_balance: { normal: number; failure: number; failure_rate: number };
  failure_rate_by_type: { type: ProductType; label: string; failure_rate: number; failures: number; rows: number }[];
  failure_modes: Record<string, number>;
  feature_stats: FeatureStat[];
  histograms: Record<
    string,
    { bin_centres: number[]; bin_width: number; normal_density: number[]; failure_density: number[] }
  >;
  risk_curves: Record<string, { bucket_mid: number[]; failure_rate: number[]; rows: number[] }>;
  correlation: { columns: string[]; matrix: number[][] };
}

export interface FeatureStep extends StepBase {
  engineered: { feature: string; label: string; formula: string; mechanism: string; why: string }[];
  feature_scores: {
    feature: string;
    label: string;
    kind: "raw" | "engineered";
    mutual_information: number;
    abs_correlation: number;
  }[];
  final_feature_set: string[];
  excluded: Record<string, string>;
  split: Record<"train" | "validation" | "test", { rows: number; failures: number; failure_rate: number }>;
}

export interface Candidate {
  key: string;
  name: string;
  family: string;
  is_baseline: boolean;
  why: string;
  strengths: string[];
  weaknesses: string[];
  best_params: Record<string, string | number>;
  search_space_size: number;
  cv_pr_auc_mean: number;
  cv_pr_auc_std: number;
  cv_fold_scores: number[];
  raw_features_cv_pr_auc: number | null;
  feature_engineering_gain: number | null;
  tuning_seconds: number;
  threshold: number;
  validation: Metrics;
  test: Metrics;
  selected: boolean;
}

export interface ModelStep extends StepBase {
  candidates: Candidate[];
  selected: string;
  selection_reason: string;
}

export interface EvaluationStep extends StepBase {
  model: string;
  threshold: number;
  test_metrics: Metrics;
  confidence_intervals: Record<"pr_auc" | "roc_auc" | "recall" | "precision", { low: number; high: number }>;
  threshold_curve: { threshold: number[]; cost: number[]; recall: number[]; precision: number[]; alerts: number[] };
  curves: Record<
    string,
    { name: string; pr: { recall: number[]; precision: number[] }; roc: { fpr: number[]; tpr: number[] } }
  >;
  reliability: { predicted: number[]; observed: number[]; count: number[] };
  importance: { feature: string; label: string; importance: number; std: number }[];
  by_type: { group: string; rows: number; failures: number; recall: number; precision: number }[];
  business: {
    test_failures: number;
    test_healthy: number;
    cost_do_nothing: number;
    cost_inspect_everything: number;
    cost_with_model: number;
    saving_vs_do_nothing: number;
    saving_share: number;
  };
  failure_modes: {
    mode: string;
    name: string;
    train_positives: number;
    status: string;
    pr_auc?: number | null;
    reliable?: boolean;
  }[];
}

export interface TrainingReport {
  meta: {
    version: string;
    trained_at: string;
    runtime_seconds: number;
    python: string;
    scikit_learn: string;
    fast_mode: boolean;
    random_state: number;
    costs: { false_negative: number; false_positive: number };
  };
  summary: {
    selected_model: string;
    selected_key: string;
    threshold: number;
    records: number;
    failures: number;
    test: Metrics;
  };
  steps: [CollectionStep, CleaningStep, EdaStep, FeatureStep, ModelStep, EvaluationStep];
}
