"use client";

import { AlertTriangle, BookOpen, CheckCircle2, Lock, RefreshCw } from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayMetric } from "@/components/ui/ClayMetric";
import {
  findDimension,
  formatLatencyMs,
  formatMetricEntries,
  formatProportionAsPercent,
  formatStatusEnum,
  readNumericMetric,
} from "@/lib/formatting/evaluation";
import type { ReplayErrorState } from "@/lib/replay/stateMachine";
import type { DemoConfigDto, EvaluationStatusDto } from "@/types/api";

interface TransparencyPanelProps {
  demoConfig: DemoConfigDto | null;
  evaluation: EvaluationStatusDto | null;
  evaluationError?: ReplayErrorState | null;
  onRefresh: () => void;
}

const THREE_STEP_STORY = [
  {
    step: "01",
    title: "Detect the unexpected.",
    body: "Rule-based logic monitors each completed round for large numerical comebacks, solo clutches, and low-equipment upsets while staying silent during normal rounds.",
  },
  {
    step: "02",
    title: "Find the decisive evidence.",
    body: "RoundLens pairs observed kills, revives, starting gear credits, and spike states into structured evidence facts while flagging incomplete timestamps or missing weapons.",
  },
  {
    step: "03",
    title: "Explain the turning point.",
    body: "Structured narrative plans choose the clearest order and render a short between-round explanation linked back to exact timeline events.",
  },
];

export function TransparencyPanel({
  demoConfig,
  evaluation,
  evaluationError,
  onRefresh,
}: TransparencyPanelProps) {
  const dims = evaluation?.dimensions ?? [];
  const detectorDim = findDimension(dims, "held_out_detector_evaluation");
  const claimsDim = findDimension(dims, "independent_claim_accuracy");
  const latencyDim = findDimension(dims, "synthetic_explanation_experiment");
  const fanResearchDim = findDimension(dims, "secondary_fan_research");
  const humanStudyDim = findDimension(dims, "fan_comprehension_study");

  const evaluableCount = readNumericMetric(detectorDim, "evaluable_count");
  const tp = readNumericMetric(detectorDim, "tp") ?? 0;
  const tn = readNumericMetric(detectorDim, "tn") ?? 0;
  const indeterminateObj = detectorDim?.metrics?.indeterminate_state_agreement as
    | Record<string, unknown>
    | undefined;
  const indetMatch =
    typeof indeterminateObj?.exact_indeterminate_matches === "number"
      ? indeterminateObj.exact_indeterminate_matches
      : 0;
  const detectorAgreed = tp + tn + indetMatch;
  const detectorDenom = detectorDim?.denominator ?? 12;

  const supportedClaims = readNumericMetric(claimsDim, "supported_claims");
  const totalClaims = readNumericMetric(claimsDim, "total_atomic_claims");
  const eligibleRounds = readNumericMetric(claimsDim, "audited_explanations");
  const detectedUpsetCoverage = readNumericMetric(claimsDim, "ai_over_all_detected_upsets");
  const normalSilenceRate = readNumericMetric(claimsDim, "normal_silence_rate");
  const warmMedianMs = readNumericMetric(latencyDim, "warm_cache_median_ms");

  const accessibleSources = readNumericMetric(fanResearchDim, "accessible_sources");
  const totalUrls = readNumericMetric(fanResearchDim, "total_supplied_urls");
  const themesCount = readNumericMetric(fanResearchDim, "themes_identified");
  const productTested = Boolean(fanResearchDim?.metrics?.product_tested);
  const participantCount = readNumericMetric(humanStudyDim, "human_participant_count") ?? 0;

  return (
    <section
      id="methodology-evaluation"
      aria-label="How RoundLens works, evaluation validation, and limitations"
      className="clay-enter space-y-8"
    >
      {/* Page Title */}
      <div className="flex flex-col gap-3 border-b border-[#E3E4E0] pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <ClayChip tone="brand">
            <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Transparency &amp; methodology</span>
          </ClayChip>
          <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight text-[#20232D] sm:text-3xl">
            How RoundLens works
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-[#555B66]">
            A clear look at how unusual rounds are selected, how AI plans stay tied to verifiable
            telemetry, and where current data and testing limits remain.
          </p>
        </div>

        <ClayButton variant="secondary" size="sm" onClick={onRefresh}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Refresh metrics</span>
        </ClayButton>
      </div>

      {evaluationError ? (
        <StatusBanner error={evaluationError} onRetry={onRefresh} compact />
      ) : null}

      {/* A. Three-Step Product Narrative */}
      <div className="grid gap-4 md:grid-cols-3">
        {THREE_STEP_STORY.map((item) => (
          <div key={item.step} className="clay-card p-5">
            <div className="font-mono text-xs font-bold text-[#6850DA]">Step {item.step}</div>
            <h2 className="mt-2 font-display text-lg font-bold text-[#20232D]">{item.title}</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-[#555B66]">{item.body}</p>
          </div>
        ))}
      </div>

      {/* B. Technical Validation Summary */}
      <div className="space-y-3">
        <div>
          <h2 className="font-display text-lg font-bold text-[#20232D]">Technical validation</h2>
          <p className="text-sm text-[#555B66]">
            Derived from the live evaluation report over frozen synthetic fixtures.
          </p>
        </div>

        {evaluation ? (
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            <ClayMetric
              label="Detector agreement"
              tone="positive"
              value={
                evaluableCount !== null
                  ? `${detectorAgreed} of ${detectorDenom} cases`
                  : "Unavailable"
              }
              sublabel="Specification-derived synthetic benchmark"
            />
            <ClayMetric
              label="Grounded explanations"
              tone="positive"
              value={
                supportedClaims !== null && totalClaims !== null
                  ? `${supportedClaims} of ${totalClaims} claims`
                  : "Unavailable"
              }
              sublabel="Agent-assisted claim audit (synthetic)"
            />
            <ClayMetric
              label="Delivery coverage"
              tone="brand"
              value={
                eligibleRounds !== null ? `${eligibleRounds} of ${eligibleRounds} eligible` : "Unavailable"
              }
              sublabel={
                detectedUpsetCoverage !== null
                  ? `${formatProportionAsPercent(detectedUpsetCoverage)} across all detected upsets`
                  : undefined
              }
            />
            <ClayMetric
              label="Normal-round silence & latency"
              tone="neutral"
              value={
                normalSilenceRate !== null
                  ? `${formatProportionAsPercent(normalSilenceRate)} silent`
                  : "Unavailable"
              }
              sublabel={
                warmMedianMs !== null
                  ? `${formatLatencyMs(warmMedianMs)} warm local ASGI median`
                  : undefined
              }
            />
          </div>
        ) : (
          <div className="clay-card p-5 text-sm text-[#555B66]">
            Evaluation metrics are currently unavailable.
          </div>
        )}
      </div>

      {/* C. Community Research & D. Data Limitations */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Community Research */}
        <div className="clay-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-base font-bold text-[#20232D]">
              Community research context
            </h2>
            <ClayChip tone="neutral">
              {productTested ? "Tested with fans" : "Not yet tested with fans"}
            </ClayChip>
          </div>
          <p className="mt-2 text-sm leading-relaxed text-[#555B66]">
            Qualitative review of public VALORANT Reddit discussions inspected{" "}
            {accessibleSources ?? "available"} of {totalUrls ?? 8} supplied threads and identified{" "}
            {themesCount ?? 5} spectator pain-point themes (fragmented viewpoints, missed turning
            points, and playback disruption). Public commenters never used RoundLens, and a formal
            primary fan study remains unconducted ({participantCount} participants).
          </p>
        </div>

        {/* Data & Evaluation Limitations */}
        <div className="rounded-[20px] border border-[#EED9B8] bg-[#FBF5EA] p-5">
          <div className="flex items-center gap-2 font-display text-base font-bold text-[#785319]">
            <Lock className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Data &amp; evaluation limitations</span>
          </div>
          <ul className="mt-2.5 space-y-1.5 text-sm text-[#6E4D17]">
            <li className="flex items-start gap-2">
              <AlertTriangle className="mt-1 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Synthetic demonstration only:</strong> Runs exclusively on verified synthetic
                fixtures; professional telemetry authorization remains{" "}
                <span className="font-mono text-xs">
                  {evaluation?.professional_data_permission_status ?? "BLOCKED_BY_PERMISSION"}
                </span>
                .
              </span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-1 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Precomputed explanations:</strong> Live external AI calls are disabled in
                public playback; explanations are served from validated precomputed caches.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <AlertTriangle className="mt-1 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Independent review &amp; human study pending:</strong> Engineering checks are
                specification-derived and agent-audited ({formatStatusEnum("NOT_REVIEWED")});
                primary fan study is {formatStatusEnum(humanStudyDim?.status ?? "NOT_CONDUCTED")}.
              </span>
            </li>
          </ul>
        </div>
      </div>

      {/* E. Expandable Technical Details (Zero raw [object Object]) */}
      {evaluation ? (
        <details className="clay-card overflow-hidden">
          <summary className="cursor-pointer bg-[#F8F8F6] px-5 py-4 font-display text-sm font-bold text-[#20232D] hover:bg-[#F1F1EE]">
            Technical evaluation details &amp; dimension breakdown ({evaluation.dimensions.length}{" "}
            records)
          </summary>

          <div className="space-y-4 border-t border-[#E3E4E0] p-5">
            {demoConfig ? (
              <p className="text-xs leading-relaxed text-[#555B66]">
                Active triggers: {demoConfig.supported_trigger_categories.join(", ")} · Disclosure:{" "}
                {evaluation.disclosure}
              </p>
            ) : null}

            <div className="grid gap-4 lg:grid-cols-2">
              {evaluation.dimensions.map((dim) => {
                const entries = formatMetricEntries(dim.metrics);
                return (
                  <div
                    key={dim.dimension_id}
                    className="rounded-[16px] border border-[#E3E4E0] bg-white p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#ECECE8] pb-2.5">
                      <h3 className="font-display text-sm font-bold text-[#20232D]">{dim.name}</h3>
                      <ClayChip tone="neutral">{formatStatusEnum(dim.status)}</ClayChip>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-[#555B66]">{dim.notes}</p>

                    {entries.length > 0 ? (
                      <dl className="mt-3 divide-y divide-[#ECECE8] text-xs">
                        {entries.map((entry) => (
                          <div key={entry.key} className="py-1.5">
                            {entry.nestedRows ? (
                              <div>
                                <dt className="font-semibold text-[#20232D]">{entry.label}</dt>
                                <dd className="mt-1 space-y-1 border-l-2 border-[#E3E4E0] pl-3">
                                  {entry.nestedRows.map((sub) => (
                                    <div
                                      key={sub.key}
                                      className="flex items-center justify-between gap-2"
                                    >
                                      <span className="text-[#555B66]">{sub.label}</span>
                                      <span className="font-mono font-semibold text-[#20232D] tabular-nums">
                                        {sub.valueText}
                                      </span>
                                    </div>
                                  ))}
                                </dd>
                              </div>
                            ) : (
                              <div className="flex items-baseline justify-between gap-2">
                                <dt className="text-[#555B66]">{entry.label}</dt>
                                <dd className="text-right font-mono font-semibold text-[#20232D] tabular-nums">
                                  {entry.valueText}
                                </dd>
                              </div>
                            )}
                          </div>
                        ))}
                      </dl>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </div>
        </details>
      ) : null}
    </section>
  );
}
