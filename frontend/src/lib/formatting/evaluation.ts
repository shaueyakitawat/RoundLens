import type { EvaluationDimensionDto } from "@/types/api";

export function formatProportionAsPercent(value: number): string {
  const pct = value * 100;
  return Number.isInteger(pct) ? `${pct}%` : `${pct.toFixed(2)}%`;
}

export function formatLatencyMs(value: number): string {
  return `${value.toFixed(2)} ms`;
}

export function formatStatusEnum(status: string): string {
  switch (status) {
    case "NOT_CONDUCTED":
      return "Not conducted";
    case "NOT_REVIEWED":
      return "Independent review pending";
    case "NOT_YET_EVALUATED":
      return "Not yet evaluated";
    case "SYNTHETIC_ENGINEERING_EVALUATION":
      return "Synthetic engineering evaluation";
    case "AGENT_ASSISTED_CLAIM_AUDIT":
      return "Agent-assisted claim audit";
    case "LAST_RECORDED_LOCAL_RUN":
      return "Earlier local run";
    case "VERIFIED_LOCALLY_NON_PUBLIC":
      return "Verified locally (non-public)";
    case "MEASURED_ON_SYNTHETIC_FIXTURES":
      return "Measured on synthetic fixtures";
    case "COMPLETED":
      return "Completed";
    case "BLOCKED_BY_PERMISSION":
      return "Blocked by permission";
    default:
      return status.toLowerCase().replaceAll("_", " ");
  }
}

const PROPORTION_KEYS = new Set([
  "warm_cache_hit_ratio",
  "precision",
  "recall",
  "f1",
  "accuracy",
  "indeterminate_agreement_rate",
  "evaluable_coverage",
  "classification_exact_accuracy",
  "trigger_set_exact_accuracy",
  "grounded_claim_rate",
  "fact_reference_resolution_rate",
  "event_reference_resolution_rate",
  "correct_round_scope_rate",
  "absence_of_excluded_future_events_rate",
  "semantic_support_rate",
  "ai_over_all_detected_upsets",
  "ai_over_eligible_rounds",
  "normal_silence_rate",
]);

const LATENCY_KEYS = new Set([
  "warm_cache_median_ms",
  "warm_cache_p95_ms",
  "historical_cold_batch_ms",
]);

const METRIC_LABELS: Record<string, string> = {
  backend_tests_passing: "Recorded backend tests passing",
  frontend_unit_tests_passing: "Recorded frontend unit tests passing",
  synthetic_exhibition_rounds_normalized: "Normalized synthetic exhibition rounds",
  deployable_synthetic_artifacts_hydrated: "Hydrated explanation artifacts",
  local_rounds_checked: "Local rounds checked",
  sequence_aligned_snapshot_comparisons: "Snapshot comparisons",
  state_mismatches: "State mismatches",
  measurement_scope: "Benchmark scope",
  warm_cache_median_ms: "Warm cache median latency",
  warm_cache_p95_ms: "Warm cache p95 latency",
  warm_cache_hit_ratio: "Warm cache hit rate",
  warm_provider_requests: "Warm provider requests",
  historical_cold_batch_ms: "Historical cold batch time",
  tp: "True positives",
  fp: "False positives",
  tn: "True negatives",
  fn: "False negatives",
  evaluable_count: "Binary evaluable rounds",
  precision: "Precision",
  recall: "Recall",
  f1: "F1 score",
  accuracy: "Binary accuracy",
  indeterminate_state_agreement: "Indeterminate case agreement",
  expected_indeterminate: "Expected indeterminate",
  actual_indeterminate: "Predicted indeterminate",
  exact_indeterminate_matches: "Exact indeterminate matches",
  indeterminate_agreement_rate: "Indeterminate agreement",
  evaluable_coverage: "Evaluable coverage",
  classification_exact_accuracy: "Classification agreement",
  trigger_set_exact_accuracy: "Trigger-set agreement",
  detector_config_fingerprint: "Detector config fingerprint",
  human_review: "Human review status",
  annotation_type: "Annotation source",
  audited_explanations: "Explanations audited",
  supported_claims: "Supported atomic claims",
  unsupported_claims: "Unsupported claims",
  contradicted_claims: "Contradicted claims",
  not_verifiable_claims: "Unverifiable claims",
  total_atomic_claims: "Total atomic claims",
  grounded_claim_rate: "Grounded claim rate",
  fact_reference_resolution_rate: "Fact references resolved",
  event_reference_resolution_rate: "Event references resolved",
  correct_round_scope_rate: "Round-scope accuracy",
  absence_of_excluded_future_events_rate: "Free of future spoilers",
  semantic_support_rate: "Semantic support rate",
  within_40_words: "Within 40 words",
  within_2_sentences: "Within 2 sentences",
  ai_over_all_detected_upsets: "Coverage across detected upsets",
  ai_over_eligible_rounds: "Coverage across AI-eligible rounds",
  normal_silence_rate: "Normal-round silence rate",
  total_supplied_urls: "Discussion URLs inspected",
  accessible_sources: "Accessible sources",
  inaccessible_sources: "Inaccessible sources",
  themes_identified: "Themes identified",
  product_tested: "Tested directly with RoundLens",
  human_participant_count: "Human participants",
  example_rating_count: "Example ratings collected",
  mean_usefulness_rating: "Mean usefulness rating",
  paired_comprehension_gain: "Paired comprehension gain",
};

export interface FormattedMetricEntry {
  key: string;
  label: string;
  valueText: string;
  nestedRows?: FormattedMetricEntry[];
}

export function formatMetricLabel(key: string): string {
  if (METRIC_LABELS[key]) {
    return METRIC_LABELS[key];
  }
  return key.replaceAll("_", " ").replace(/^\w/, (c) => c.toUpperCase());
}

export function formatMetricPrimitive(key: string, value: unknown): string {
  if (value === null || value === undefined) {
    return "Unavailable";
  }
  if (typeof value === "boolean") {
    if (key === "product_tested") {
      return value ? "Tested with fans" : "Not yet tested with fans";
    }
    return value ? "Yes" : "No";
  }
  if (typeof value === "number") {
    if (!Number.isFinite(value)) return "Unavailable";
    if (PROPORTION_KEYS.has(key)) {
      return formatProportionAsPercent(value);
    }
    if (LATENCY_KEYS.has(key)) {
      return formatLatencyMs(value);
    }
    return Number.isInteger(value) ? value.toLocaleString() : value.toFixed(2);
  }
  if (typeof value === "string") {
    if (
      value === "NOT_CONDUCTED" ||
      value === "NOT_REVIEWED" ||
      value === "NOT_YET_EVALUATED" ||
      value === "BLOCKED_BY_PERMISSION" ||
      value === "COMPLETED"
    ) {
      return formatStatusEnum(value);
    }
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => String(item)).join(", ");
  }
  return "Structured detail";
}

export function formatMetricEntries(
  metrics: Record<string, unknown>
): FormattedMetricEntry[] {
  return Object.entries(metrics).map(([key, value]) => {
    if (value && typeof value === "object" && !Array.isArray(value)) {
      const nestedEntries = formatMetricEntries(value as Record<string, unknown>);
      return {
        key,
        label: formatMetricLabel(key),
        valueText: `${nestedEntries.length} fields`,
        nestedRows: nestedEntries,
      };
    }
    return {
      key,
      label: formatMetricLabel(key),
      valueText: formatMetricPrimitive(key, value),
    };
  });
}

export function findDimension(
  dimensions: EvaluationDimensionDto[],
  dimensionId: string
): EvaluationDimensionDto | undefined {
  return dimensions.find((d) => d.dimension_id === dimensionId);
}

export function readNumericMetric(
  dim: EvaluationDimensionDto | undefined,
  key: string
): number | null {
  const raw = dim?.metrics?.[key];
  return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
}
