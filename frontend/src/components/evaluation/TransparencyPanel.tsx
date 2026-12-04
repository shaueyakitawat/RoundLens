"use client";

import { Database, Lock, RefreshCw } from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import type { ReplayErrorState } from "@/lib/replay/stateMachine";
import type { DemoConfigDto, EvaluationStatusDto } from "@/types/api";

interface TransparencyPanelProps {
  demoConfig: DemoConfigDto | null;
  evaluation: EvaluationStatusDto | null;
  evaluationError?: ReplayErrorState | null;
  onRefresh: () => void;
}

export function TransparencyPanel({
  demoConfig,
  evaluation,
  evaluationError,
  onRefresh,
}: TransparencyPanelProps) {
  return (
    <section
      id="methodology-evaluation"
      aria-label="Methodology, permissions, and evaluation status"
      className="rounded-xl border border-[#262D3B] bg-[#141820] p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#262D3B] pb-3">
        <div>
          <h2 className="text-sm font-semibold text-[#F3F4F6]">
            Methodology, Data Governance &amp; Evaluation Status
          </h2>
          <p className="mt-0.5 text-xs text-[#9CA3AF]">
            Transparent engineering metrics and unresolved professional data gates.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex items-center gap-1.5 rounded border border-[#262D3B] bg-[#1B202A] px-2.5 py-1 text-xs text-[#D1D5DB] hover:text-white"
        >
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
          Refresh Status
        </button>
      </div>

      {demoConfig && (
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="rounded-lg border border-[#262D3B] bg-[#0B0D12] p-3 text-xs">
            <div className="flex items-center gap-1.5 font-medium text-[#F3F4F6]">
              <Database className="h-3.5 w-3.5 text-[#38BDF8]" aria-hidden="true" />
              <span>Synthetic Replay Scope &amp; Triggers</span>
            </div>
            <p className="mt-1.5 text-[#9CA3AF]">
              Enabled triggers: {demoConfig.supported_trigger_categories.join(", ")}.
              Explanations are precomputed from deterministic contextual facts using
              grounded NarrativePlan selection with verified deterministic fallback.
              Recorded replay offsets compress gaps to 180ms–6000ms (simulated order uses fixed intervals).
            </p>
          </div>

          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs">
            <div className="flex items-center gap-1.5 font-medium text-amber-200">
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Professional Match Permission Gate</span>
            </div>
            <p className="mt-1.5 text-amber-100/90">
              {evaluation?.professional_data_permission_status ??
                "BLOCKED_BY_PERMISSION — professional telemetry is not transmitted or published."}
            </p>
          </div>
        </div>
      )}

      {evaluation ? (
        <div className="mt-4 space-y-3">
          <p className="text-xs text-[#9CA3AF]">{evaluation.disclosure}</p>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {evaluation.dimensions.map((dim) => {
              const notEvaluated =
                dim.status === "NOT_YET_EVALUATED" || dim.status === "NOT_CONDUCTED";
              return (
                <div
                  key={dim.dimension_id}
                  className="rounded-lg border border-[#262D3B] bg-[#1B202A] p-3 text-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-semibold text-[#F3F4F6]">{dim.name}</h3>
                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                        notEvaluated
                          ? "bg-[#0B0D12] text-[#9CA3AF]"
                          : "bg-emerald-500/15 text-emerald-300"
                      }`}
                    >
                      {dim.status}
                    </span>
                  </div>
                  {dim.denominator !== null && dim.denominator !== undefined && (
                    <p className="mt-1 font-mono text-[11px] text-[#D1D5DB] tabular-nums">
                      Denominator: {dim.denominator}
                    </p>
                  )}
                  <p className="mt-1.5 text-[11px] leading-relaxed text-[#9CA3AF]">
                    {dim.notes}
                  </p>
                  {dim.dimension_id === "independent_claim_accuracy" &&
                    typeof dim.metrics?.supported_claims === "number" &&
                    typeof dim.metrics?.total_atomic_claims === "number" && (
                      <p className="mt-1 font-mono text-[10px] text-[#D1D5DB] tabular-nums">
                        Claims: {dim.metrics.supported_claims}/{dim.metrics.total_atomic_claims} · Fact refs: {String(dim.metrics.fact_reference_resolution_rate ?? "–")} · Semantic: {String(dim.metrics.semantic_support_rate ?? "–")}
                      </p>
                    )}
                  {typeof dim.metrics?.human_participant_count === "number" && (
                    <p className="mt-1 font-mono text-[10px] text-[#9CA3AF] tabular-nums">
                      human_participant_count: {dim.metrics.human_participant_count}
                      {dim.metrics.product_tested === false ? " · commenters have not tested RoundLens" : ""}
                    </p>
                  )}
                  {typeof dim.metrics?.human_review === "string" && (
                    <p className="mt-1 font-mono text-[10px] text-[#9CA3AF]">
                      human_review: {dim.metrics.human_review} (synthetic only; unreviewed externally)
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : evaluationError ? (
        <div className="mt-3">
          <StatusBanner error={evaluationError} onRetry={onRefresh} compact />
        </div>
      ) : (
        <p className="mt-3 text-xs text-[#9CA3AF]">
          Evaluation status unavailable while backend is unreachable.
        </p>
      )}
    </section>
  );
}
