"use client";

import { ChevronDown, ChevronUp, Database, Lock, RefreshCw } from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import type { ReplayErrorState } from "@/lib/replay/stateMachine";
import type { DemoConfigDto, EvaluationStatusDto } from "@/types/api";

interface TransparencyPanelProps {
  demoConfig: DemoConfigDto | null;
  evaluation: EvaluationStatusDto | null;
  evaluationError?: ReplayErrorState | null;
  expanded: boolean;
  onToggle: () => void;
  onRefresh: () => void;
}

export function TransparencyPanel({
  demoConfig,
  evaluation,
  evaluationError,
  expanded,
  onToggle,
  onRefresh,
}: TransparencyPanelProps) {
  return (
    <section
      id="methodology-evaluation"
      aria-label="Methodology, permissions, and evaluation status"
      className="mt-6"
    >
      <ClayCard variant="surface" padding="md">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-sm font-extrabold text-[#24233B] sm:text-base">
                Methodology, Data Governance &amp; Evaluation Status
              </h2>
              <ClayChip tone="positive">Synthetic Demo Verified</ClayChip>
              <ClayChip tone="warning">Pro Data: Blocked</ClayChip>
            </div>
            <p className="mt-1 text-xs text-[#615D78]">
              Transparent engineering metrics, unresolved professional data gates, and study status.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {expanded ? (
              <ClayButton variant="secondary" size="sm" onClick={onRefresh}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Refresh Status</span>
              </ClayButton>
            ) : null}
            <ClayButton
              variant="soft"
              size="sm"
              aria-expanded={expanded}
              onClick={onToggle}
            >
              <span>{expanded ? "Hide Details" : "Inspect Methodology"}</span>
              {expanded ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </ClayButton>
          </div>
        </div>

        {!expanded && evaluationError ? (
          <div className="mt-3">
            <StatusBanner error={evaluationError} onRetry={onRefresh} compact />
          </div>
        ) : null}

        {expanded ? (
          <div className="mt-4 space-y-4 border-t border-[#E4DFF2] pt-4">
            {demoConfig ? (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="clay-elevated p-4 text-xs">
                  <div className="flex items-center gap-2 font-extrabold text-[#4F32B3]">
                    <Database className="h-4 w-4" aria-hidden="true" />
                    <span>Synthetic Replay Scope &amp; Triggers</span>
                  </div>
                  <p className="mt-2 leading-relaxed text-[#4E4A66]">
                    Enabled triggers:{" "}
                    <code className="font-semibold">
                      {demoConfig.supported_trigger_categories.join(", ")}
                    </code>
                    . Explanations are precomputed from deterministic contextual facts using
                    grounded NarrativePlan selection with verified deterministic fallback. Recorded
                    replay offsets compress gaps to 180ms–6000ms (simulated order uses fixed
                    intervals).
                  </p>
                </div>

                <div className="rounded-[18px] border border-[#F8D89B]/85 bg-[#FFF8EB] p-4 text-xs shadow-[inset_0_2px_3px_rgba(255,255,255,0.9)]">
                  <div className="flex items-center gap-2 font-extrabold text-[#7A4C0E]">
                    <Lock className="h-4 w-4" aria-hidden="true" />
                    <span>Professional Match Permission Gate</span>
                  </div>
                  <p className="mt-2 font-medium leading-relaxed text-[#7A4C0E]">
                    {evaluation?.professional_data_permission_status ??
                      "BLOCKED_BY_PERMISSION — professional telemetry is not transmitted or published."}
                  </p>
                </div>
              </div>
            ) : null}

            {evaluation ? (
              <div className="space-y-3">
                <p className="text-xs leading-relaxed text-[#615D78]">{evaluation.disclosure}</p>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                  {evaluation.dimensions.map((dim) => {
                    const notEvaluated =
                      dim.status === "NOT_YET_EVALUATED" || dim.status === "NOT_CONDUCTED";
                    return (
                      <div key={dim.dimension_id} className="clay-elevated p-4 text-xs">
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="font-display font-extrabold text-[#24233B]">
                            {dim.name}
                          </h3>
                          <ClayChip
                            tone={notEvaluated ? "neutral" : "positive"}
                            className="shrink-0 text-[10px]"
                          >
                            {dim.status}
                          </ClayChip>
                        </div>

                        <p className="mt-2 leading-relaxed text-[#615D78]">{dim.notes}</p>

                        {Object.keys(dim.metrics).length > 0 ? (
                          <dl className="mt-2.5 flex flex-wrap gap-1.5">
                            {Object.entries(dim.metrics).map(([k, v]) => (
                              <div
                                key={k}
                                className="rounded-full bg-[#F2EFFC] px-2.5 py-0.5 text-[11px]"
                              >
                                <dt className="inline text-[#615D78]">{k}: </dt>
                                <dd className="inline font-mono font-semibold text-[#24233B]">
                                  {String(v ?? "—")}
                                </dd>
                              </div>
                            ))}
                          </dl>
                        ) : null}
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : evaluationError ? (
              <StatusBanner error={evaluationError} onRetry={onRefresh} compact />
            ) : (
              <p className="text-xs text-[#615D78]">
                Loading evaluation methodology disclosures…
              </p>
            )}
          </div>
        ) : null}
      </ClayCard>
    </section>
  );
}
