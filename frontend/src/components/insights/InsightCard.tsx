"use client";

import {
  AlertTriangle,
  ArrowRight,
  Award,
  CheckCircle2,
  Coins,
  FileSearch,
  HeartPulse,
  Loader2,
  Lock,
  RefreshCw,
  SkipForward,
  Sparkles,
} from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayProgress } from "@/components/ui/ClayProgress";
import type { FreshGenerationUiState } from "@/hooks/useReplaySession";
import {
  extractAdvantageReversalVisual,
  extractClutchVisual,
  extractEconomyUpsetVisual,
  formatCredits,
} from "@/lib/formatting/evidence";
import {
  buildAdvantageReversalStages,
  formatOptionalCredits,
  getTeamPalette,
} from "@/lib/formatting/presentation";
import { isLastNavigationRound, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto } from "@/types/api";

interface InsightCardProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
  freshGeneration?: FreshGenerationUiState;
  onOpenEvidence: () => void;
  onNextRound: () => void;
  onRetryExplanation: () => void;
  onRegenerateExplanation?: () => void;
}

const TRIGGER_LABELS: Record<string, string> = {
  ADVANTAGE_REVERSAL: "Advantage reversal",
  CLUTCH: "Clutch",
  ECONOMY_UPSET: "Economy upset",
};

export function InsightCard({
  matchDetail,
  state,
  freshGeneration,
  onOpenEvidence,
  onNextRound,
  onRetryExplanation,
  onRegenerateExplanation,
}: InsightCardProps) {
  const inReviewStage =
    state.lifecycle === "ROUND_COMPLETE" ||
    state.lifecycle === "BUY_PHASE" ||
    state.lifecycle === "MATCH_COMPLETE";

  if (!inReviewStage) {
    return null;
  }

  const analysis = state.completedAnalysis;
  const explanation = state.explanation;
  const teams = matchDetail.teams;
  const players = state.roundStart?.players ?? matchDetail.roster;
  const hasNext = !isLastNavigationRound(state);

  // Normal round silence: calm single-line disclosure without heading or promotional filler
  if (explanation?.delivery_status === "SILENT_NORMAL_ROUND") {
    return (
      <section
        aria-label="Round review status"
        className="clay-enter flex flex-wrap items-center justify-between gap-3 rounded-[16px] border border-[#DDDFDA] bg-[#EAEBE7] px-4 py-3 text-sm text-[#555B66]"
      >
        <div className="space-y-0.5">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-[#237557]" aria-hidden="true" />
            <span className="font-medium text-[#20232D]">
              Round {state.roundNumber} concluded normally — RoundLens stays quiet during routine
              rounds.
            </span>
          </div>
          <p className="pl-6.5 text-xs text-[#555B66]">
            No 2+ player swing, solo clutch (1v2+), or &le;0.60 equipment upset occurred — keeping
            your view distraction-free between ordinary rounds.
          </p>
        </div>

        {state.lifecycle === "BUY_PHASE" && hasNext ? (
          <ClayButton variant="secondary" size="sm" onClick={onNextRound}>
            <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Next round</span>
          </ClayButton>
        ) : null}
      </section>
    );
  }

  if (state.explanationError && !explanation) {
    return <StatusBanner error={state.explanationError} onRetry={onRetryExplanation} />;
  }

  if (!explanation) {
    return (
      <div className="clay-card clay-enter flex flex-wrap items-center justify-between gap-3 p-4">
        <span className="text-sm text-[#555B66]">
          {analysis
            ? `Round ${state.roundNumber} complete. Loading contextual summary…`
            : `Settling Round ${state.roundNumber}…`}
        </span>
        <ClayButton variant="secondary" size="sm" onClick={onRetryExplanation}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Retry</span>
        </ClayButton>
      </div>
    );
  }

  if (explanation.delivery_status === "BLOCKED_BY_PERMISSION") {
    return (
      <div className="clay-card clay-enter border-[#EED9B8] bg-[#FBF5EA] p-4 sm:p-5">
        <div className="flex items-start gap-3">
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[#886222]" aria-hidden="true" />
          <div>
            <h2 className="font-display text-base font-bold text-[#20232D]">
              Restricted dataset access
            </h2>
            <p className="mt-1 text-sm text-[#555B66]">
              {explanation.explanation ??
                "Match telemetry cannot be processed without explicit data permissions."}
            </p>
          </div>
        </div>
      </div>
    );
  }

  // Calm neutral message for evidence-based abstention
  if (explanation.delivery_status === "ABSTAINED") {
    return (
      <section
        aria-label="Between-round review abstained"
        className="clay-card clay-enter border-[#DDDFDA] bg-[#F8F8F6] p-5"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="max-w-2xl">
            <div className="text-xs font-semibold text-[#555B66]">Round summary withheld</div>
            <h2 className="mt-1 font-display text-lg font-bold text-[#20232D]">
              Insufficient Grounded Evidence — Abstained
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-[#555B66]">
              {explanation.explanation ??
                "Recorded round details do not verify how or why the outcome shifted without guessing."}
            </p>
            {explanation.uncertainty_notice ? (
              <p className="mt-2 text-xs text-[#785319]">{explanation.uncertainty_notice}</p>
            ) : null}
          </div>

          {analysis?.evidence_available ? (
            <ClayButton variant="secondary" size="sm" onClick={onOpenEvidence}>
              <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
              <span>View evidence</span>
            </ClayButton>
          ) : null}
        </div>
      </section>
    );
  }

  const facts = analysis?.contextual_facts ?? [];
  const citedFactIds = new Set(explanation.supporting_fact_ids ?? []);

  const reversalVisual = extractAdvantageReversalVisual(facts, teams, citedFactIds);
  const normalizedReversal = reversalVisual
    ? buildAdvantageReversalStages(reversalVisual)
    : null;
  const clutchVisual = extractClutchVisual(facts, teams, players, citedFactIds);
  const economyVisual = extractEconomyUpsetVisual(facts, teams, citedFactIds);

  const eqByTeam = new Map(
    (state.roundStart?.team_equipment ?? []).map((item) => [item.team_id, item])
  );
  const teamA = teams[0];
  const teamB = teams[1];
  const fallbackEqA = teamA ? eqByTeam.get(teamA.team_id)?.equipment_value : null;
  const fallbackEqB = teamB ? eqByTeam.get(teamB.team_id)?.equipment_value : null;
  const maxEq = Math.max(
    1,
    economyVisual?.winnerEquipment ?? 0,
    economyVisual?.loserEquipment ?? 0,
    fallbackEqA ?? 0,
    fallbackEqB ?? 0
  );

  const isAi = explanation.generation_source === "AI_NARRATIVE_PLAN";
  const hasRichVisual = Boolean(reversalVisual || clutchVisual || economyVisual);

  const resolveTeamPaletteByName = (teamName: string, fallbackIndex: number) => {
    const idx = teams.findIndex((t) => t.name === teamName);
    return getTeamPalette(teams[idx >= 0 ? idx : fallbackIndex], idx >= 0 ? idx : fallbackIndex);
  };

  return (
    <section
      aria-label="Between-round contextual insight"
      aria-live="polite"
      className="clay-insight clay-enter p-4 sm:p-5"
    >
      {/* Editorial Eyebrow + Source Attribution */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#B6A7FF]">
            Turning point
          </span>
          {explanation.primary_trigger ? (
            <ClayChip tone="darkNeutral">
              {TRIGGER_LABELS[explanation.primary_trigger] ?? explanation.primary_trigger}
            </ClayChip>
          ) : null}
          <ClayChip tone="darkNeutral">
            {isAi
              ? freshGeneration?.response?.fresh_status === "FRESH_AI_EXPLANATION" &&
                !explanation.cache_hit
                ? "Generated with Gemini · Freshly generated"
                : "AI-planned · grounded evidence"
              : "Verified summary · deterministic fallback"}
          </ClayChip>
          {explanation.cache_hit ? <ClayChip tone="darkNeutral">Precomputed</ClayChip> : null}
          {explanation.model_identifier ? (
            <ClayChip tone="darkNeutral">{explanation.model_identifier}</ClayChip>
          ) : null}
          {freshGeneration?.response?.fresh_status === "FRESH_AI_EXPLANATION" &&
          !explanation.cache_hit ? (
            <>
              {freshGeneration.response.generation_latency_ms != null ? (
                <ClayChip tone="darkNeutral">
                  {Math.round(freshGeneration.response.generation_latency_ms)} ms
                </ClayChip>
              ) : null}
              <ClayChip tone="darkNeutral">
                Validation:{" "}
                {freshGeneration.response.grounding_validation_status === "PASSED"
                  ? "Evidence verified"
                  : freshGeneration.response.grounding_validation_status}
              </ClayChip>
              {freshGeneration.response.token_usage?.total_tokens != null ? (
                <ClayChip tone="darkNeutral">
                  {freshGeneration.response.token_usage.total_tokens} tokens
                </ClayChip>
              ) : null}
            </>
          ) : null}
        </div>

        <span className="text-xs text-[#A3A8B5]">Round {state.roundNumber}</span>
      </div>

      {/* Headline + Why This Outcome Was Unexpected */}
      <h2 className="mt-2.5 font-display text-[22px] font-bold leading-snug tracking-tight text-white sm:text-[26px]">
        {explanation.headline}
      </h2>

      <div className="mt-2 space-y-1">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-[#B6A7FF]">
          Why this round turned
        </div>
        <p className="max-w-3xl text-sm leading-relaxed text-[#D0D4DF] sm:text-[15px]">
          {explanation.explanation}
        </p>
      </div>

      {/* Evidence-Backed Visualizations on Dark Elevated Cards (#2D313F) */}
      {hasRichVisual ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {/* 1. Advantage Reversal Progression (Strict Verified Stages Only) */}
          {reversalVisual && normalizedReversal ? (
            <div
              className={`rounded-[16px] border border-white/10 bg-[#2D313F] p-4 ${
                !clutchVisual && !economyVisual ? "sm:col-span-2" : ""
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#C2C7D4]">
                <span>{normalizedReversal.peakLeaderStatement}</span>
                <span>{normalizedReversal.recoveringTeamName} perspective</span>
              </div>

              <div
                className={`mt-3 grid gap-2.5 ${
                  normalizedReversal.stages.length === 1
                    ? "grid-cols-1 max-w-xs"
                    : normalizedReversal.stages.length === 2
                      ? "grid-cols-2"
                      : "grid-cols-3"
                }`}
              >
                {normalizedReversal.stages.map((stage, idx) => {
                  const stageClass =
                    stage.tone === "deficit"
                      ? "bg-[#3B2630] border-[#B74962]/50 text-[#F9B4C3]"
                      : stage.tone === "parity"
                        ? "bg-[#252936] border-white/15 text-white"
                        : "bg-[#1F352E] border-[#42A884]/45 text-[#9EEAD0]";
                  return (
                    <div
                      key={`${stage.label}-${idx}`}
                      className={`rounded-[14px] border px-3 py-2.5 text-center ${stageClass}`}
                    >
                      <div className="text-xs font-medium opacity-85">{stage.label}</div>
                      <div className="mt-1 font-display text-[32px] font-extrabold leading-none tabular-nums sm:text-[38px]">
                        {stage.countText}
                      </div>
                      <div className="mt-1 text-xs opacity-80">{stage.sublabel}</div>
                    </div>
                  );
                })}
              </div>

              {reversalVisual.burstKillCount != null &&
              reversalVisual.burstDurationSeconds != null ? (
                <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#D0D4DF]">
                  <ClayChip tone="darkNeutral">
                    {reversalVisual.burstKillCount} eliminations in{" "}
                    {reversalVisual.burstDurationSeconds.toFixed(1)}s ·{" "}
                    {state.timingMode === "RECORDED_TIMESTAMPS"
                      ? "Round-relative timing"
                      : "Simulated event order"}
                  </ClayChip>
                  {reversalVisual.resurrectionAssisted ? (
                    <ClayChip tone="darkNeutral">
                      <HeartPulse className="h-3.5 w-3.5 text-[#9EEAD0]" aria-hidden="true" />
                      <span>Resurrection-assisted recovery</span>
                    </ClayChip>
                  ) : null}
                </div>
              ) : reversalVisual.resurrectionAssisted ? (
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <ClayChip tone="darkNeutral">
                    <HeartPulse className="h-3.5 w-3.5 text-[#9EEAD0]" aria-hidden="true" />
                    <span>Resurrection-assisted recovery</span>
                  </ClayChip>
                </div>
              ) : null}
            </div>
          ) : null}

          {/* 2. Clutch Sequence Spotlight */}
          {clutchVisual ? (
            <div
              className={`rounded-[16px] border border-white/10 bg-[#2D313F] p-4 ${
                !reversalVisual && !economyVisual ? "sm:col-span-2" : ""
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-medium text-[#C2C7D4]">
                    <Award className="h-3.5 w-3.5 text-[#9EEAD0]" aria-hidden="true" />
                    <span>Last-player situation</span>
                  </div>
                  <div className="mt-1.5 font-display text-lg font-bold text-white">
                    {clutchVisual.playerName}
                    {clutchVisual.teamName ? ` · ${clutchVisual.teamName}` : ""}
                  </div>
                  <p className="mt-0.5 text-xs text-[#C2C7D4]">
                    {clutchVisual.killsInClutch} verified eliminations
                  </p>
                </div>
                <div className="font-display text-[36px] font-extrabold leading-none text-[#9EEAD0] tabular-nums">
                  {clutchVisual.defeatedLabel}
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                {clutchVisual.objectiveCompleted ? (
                  <ClayChip tone="positive">
                    Objective completed · {clutchVisual.endingReason ?? "Verified"}
                  </ClayChip>
                ) : (
                  <ClayChip tone="darkNeutral">Objective not completed</ClayChip>
                )}
                {clutchVisual.resurrectionNote ? (
                  <ClayChip tone="darkNeutral">
                    <HeartPulse className="h-3.5 w-3.5 text-[#9EEAD0]" aria-hidden="true" />
                    <span>Resurrection-assisted recovery</span>
                  </ClayChip>
                ) : null}
              </div>
            </div>
          ) : null}

          {/* 3. Economy Upset Proportional Comparison */}
          {economyVisual ? (
            (() => {
              const winnerPalette = resolveTeamPaletteByName(economyVisual.winnerTeamName, 0);
              const loserPalette = resolveTeamPaletteByName(economyVisual.loserTeamName, 1);
              return (
                <div
                  className={`rounded-[16px] border border-white/10 bg-[#2D313F] p-4 ${
                    !reversalVisual && !clutchVisual ? "sm:col-span-2" : ""
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="flex items-center gap-1.5 font-medium text-[#C2C7D4]">
                      <Coins className="h-3.5 w-3.5 text-[#F4D08A]" aria-hidden="true" />
                      <span>Starting Equipment Comparison</span>
                    </span>
                    <span className="text-[#D0D4DF] tabular-nums">
                      {economyVisual.ratioValue.toFixed(2)}x ratio ·{" "}
                      {formatCredits(Math.abs(economyVisual.disparityValue))} gap
                    </span>
                  </div>

                  <div className="mt-3 space-y-3 text-sm">
                    <div>
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <span className="flex items-center gap-2 font-semibold text-white">
                          <span
                            aria-hidden="true"
                            className="h-2.5 w-2.5 rounded-full"
                            style={{ backgroundColor: winnerPalette.accentHex }}
                          />
                          <span>{economyVisual.winnerTeamName}</span>
                          <span className="text-xs font-normal text-[#9EEAD0]">Won round</span>
                        </span>
                        <span className="font-mono font-bold text-white tabular-nums">
                          {formatCredits(economyVisual.winnerEquipment)}
                        </span>
                      </div>
                      <ClayProgress
                        value={economyVisual.winnerEquipment}
                        max={maxEq}
                        barColorClass={
                          winnerPalette.key === "vanguard" ? "bg-[#5B86F2]" : "bg-[#E06D87]"
                        }
                        trackClassName="bg-white/12"
                        label={`${economyVisual.winnerTeamName} starting equipment`}
                      />
                    </div>

                    <div>
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <span className="flex items-center gap-2 font-semibold text-[#D0D4DF]">
                          <span
                            aria-hidden="true"
                            className="h-2.5 w-2.5 rounded-full"
                            style={{ backgroundColor: loserPalette.accentHex }}
                          />
                          <span>{economyVisual.loserTeamName}</span>
                          <span className="text-xs font-normal text-[#A3A8B5]">Lost round</span>
                        </span>
                        <span className="font-mono font-semibold text-[#D0D4DF] tabular-nums">
                          {formatCredits(economyVisual.loserEquipment)}
                        </span>
                      </div>
                      <ClayProgress
                        value={economyVisual.loserEquipment}
                        max={maxEq}
                        barColorClass={
                          loserPalette.key === "vanguard" ? "bg-[#5B86F2]" : "bg-[#E06D87]"
                        }
                        trackClassName="bg-white/12"
                        label={`${economyVisual.loserTeamName} starting equipment`}
                      />
                    </div>
                  </div>
                </div>
              );
            })()
          ) : null}
        </div>
      ) : (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="rounded-[14px] border border-white/10 bg-[#2D313F] px-3.5 py-2.5">
            <div className="text-xs text-[#C2C7D4]">
              {teamA?.name ?? "Vanguard"} starting credits
            </div>
            <div className="mt-0.5 font-mono text-base font-bold text-white tabular-nums">
              {formatOptionalCredits(fallbackEqA)}
            </div>
          </div>
          <div className="rounded-[14px] border border-white/10 bg-[#2D313F] px-3.5 py-2.5">
            <div className="text-xs text-[#C2C7D4]">
              {teamB?.name ?? "Citadel"} starting credits
            </div>
            <div className="mt-0.5 font-mono text-base font-bold text-white tabular-nums">
              {formatOptionalCredits(fallbackEqB)}
            </div>
          </div>
        </div>
      )}

      {/* Calm Limitation Note */}
      {explanation.uncertainty_notice ? (
        <div className="mt-4 flex items-start gap-2 rounded-[12px] border border-[#F4D08A]/25 bg-[#332E24] px-3.5 py-2 text-xs text-[#F5DEB0]">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{explanation.uncertainty_notice}</span>
        </div>
      ) : null}

      {/* Actions Footer */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-white/12 pt-3.5">
        <div className="flex flex-wrap items-center gap-3">
          {analysis?.evidence_available !== false ? (
            <ClayButton variant="primary" size="md" onClick={onOpenEvidence}>
              <FileSearch className="h-4 w-4" aria-hidden="true" />
              <span>View evidence</span>
            </ClayButton>
          ) : null}
          {matchDetail.is_synthetic &&
          analysis?.round_classification === "UPSET" &&
          analysis.insight_quality !== "OUTCOME_ONLY" &&
          analysis.insight_quality !== "INSUFFICIENT_DATA" &&
          onRegenerateExplanation ? (
            <ClayButton
              variant="secondary"
              size="sm"
              disabled={Boolean(freshGeneration?.isGenerating)}
              onClick={onRegenerateExplanation}
            >
              {freshGeneration?.isGenerating ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  <span>Generating with Gemini…</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-3.5 w-3.5 text-[#6850DA]" aria-hidden="true" />
                  <span>Generate fresh AI insight</span>
                </>
              )}
            </ClayButton>
          ) : null}
          <span className="text-xs text-[#B8BECB]">
            {explanation.supporting_fact_ids.length} facts · {explanation.supporting_event_ids.length}{" "}
            events linked
          </span>
        </div>

        {state.lifecycle === "BUY_PHASE" && hasNext ? (
          <ClayButton
            variant="secondary"
            size="sm"
            onClick={onNextRound}
          >
            <span>Next round</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </ClayButton>
        ) : null}
      </div>

      {freshGeneration?.errorMessage ? (
        <div
          role="status"
          aria-live="polite"
          className="mt-3 flex items-start gap-2 rounded-[12px] border border-[#F4D08A]/25 bg-[#332E24] px-3.5 py-2 text-xs text-[#F5DEB0]"
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{freshGeneration.errorMessage}</span>
        </div>
      ) : null}
    </section>
  );
}
