"use client";

import {
  ArrowRight,
  Coins,
  FileSearch,
  Lock,
  SkipForward,
  Sparkles,
  Swords,
  Trophy,
} from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import {
  extractAdvantageReversalVisual,
  extractClutchVisual,
  extractEconomyUpsetVisual,
  formatCredits,
} from "@/lib/formatting/evidence";
import { isLastNavigationRound, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto } from "@/types/api";

interface InsightCardProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
  onOpenEvidence: () => void;
  onNextRound: () => void;
  onRetryExplanation: () => void;
}

const TRIGGER_LABELS: Record<string, string> = {
  ADVANTAGE_REVERSAL: "Advantage Reversal",
  CLUTCH: "Clutch Sequence",
  ECONOMY_UPSET: "Economy Upset",
};

export function InsightCard({
  matchDetail,
  state,
  onOpenEvidence,
  onNextRound,
  onRetryExplanation,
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

  // Normal round silence: render NO insight card and NO generic AI filler
  if (explanation?.delivery_status === "SILENT_NORMAL_ROUND") {
    return (
      <section
        aria-label="Round review status"
        className="rounded-xl border border-[#262D3B] bg-[#141820] px-4 py-3 text-xs text-[#9CA3AF]"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>
            Round {state.roundNumber} concluded normally — RoundLens stays quiet during routine rounds.
          </span>
          {state.lifecycle === "BUY_PHASE" && !isLastNavigationRound(state) && (
            <button
              type="button"
              onClick={onNextRound}
              className="inline-flex items-center gap-1 rounded border border-[#262D3B] bg-[#1B202A] px-2.5 py-1 text-xs font-medium text-[#F3F4F6] hover:text-white"
            >
              <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
              Next Round ({Math.ceil(state.buyPhaseRemainingSeconds)}s)
            </button>
          )}
        </div>
      </section>
    );
  }

  if (state.explanationError) {
    return <StatusBanner error={state.explanationError} onRetry={onRetryExplanation} compact />;
  }

  if (!explanation) {
    return (
      <section
        aria-label="Preparing round explanation"
        className="rounded-xl border border-[#262D3B] bg-[#141820] p-4 text-sm text-[#9CA3AF]"
      >
        Verifying completed-round contextual evidence…
      </section>
    );
  }

  if (explanation.delivery_status === "ABSTAINED") {
    return (
      <section
        aria-label="Insufficient evidence notice"
        className="rounded-xl border border-[#262D3B] bg-[#141820] p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <p className="text-xs font-semibold uppercase tracking-wider text-amber-300">
              Insufficient Grounded Evidence — Abstained
            </p>
            <p className="text-sm text-[#D1D5DB]">
              Round {state.roundNumber} lacked sufficient verifiable contextual evidence for a grounded explanation, so RoundLens abstained rather than speculating.
            </p>
          </div>
          {state.lifecycle === "BUY_PHASE" && !isLastNavigationRound(state) && (
            <button
              type="button"
              onClick={onNextRound}
              className="inline-flex items-center gap-1 rounded border border-[#262D3B] bg-[#1B202A] px-3 py-1.5 text-xs font-medium text-[#F3F4F6] hover:text-white"
            >
              <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
              Next Round ({Math.ceil(state.buyPhaseRemainingSeconds)}s)
            </button>
          )}
        </div>
      </section>
    );
  }

  if (explanation.delivery_status === "BLOCKED_BY_PERMISSION") {
    return (
      <section
        aria-label="Permission restricted explanation"
        className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-100"
      >
        <div className="flex items-center gap-2 font-medium">
          <Lock className="h-4 w-4 text-amber-300" aria-hidden="true" />
          <span>Explanation withheld due to dataset permission boundaries.</span>
        </div>
      </section>
    );
  }

  if (explanation.delivery_status !== "READY") {
    return (
      <section
        aria-label="Explanation unavailable"
        className="rounded-xl border border-[#262D3B] bg-[#141820] p-4 text-sm text-[#9CA3AF]"
      >
        {explanation.uncertainty_notice ??
          "Between-round explanation is unavailable for this round state."}
      </section>
    );
  }

  const facts = analysis?.contextual_facts ?? [];
  const citedSet = new Set(explanation.supporting_fact_ids);
  const primaryTrigger = explanation.primary_trigger;

  const advVisual =
    primaryTrigger === "ADVANTAGE_REVERSAL"
      ? extractAdvantageReversalVisual(facts, teams, citedSet)
      : null;
  const clutchVisual =
    primaryTrigger === "CLUTCH"
      ? extractClutchVisual(facts, teams, players, citedSet)
      : null;
  const ecoVisual =
    primaryTrigger === "ECONOMY_UPSET"
      ? extractEconomyUpsetVisual(facts, teams, citedSet)
      : null;

  const isAi = explanation.generation_source === "AI_NARRATIVE_PLAN";
  const generationLabel = isAi
    ? "AI-planned · grounded evidence"
    : "Verified summary · deterministic fallback";

  return (
    <section
      aria-label="Between-round contextual insight"
      className="rounded-xl border border-[#FF4655]/45 bg-[#141820] p-5 shadow-lg shadow-black/25"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            {primaryTrigger && (
              <span className="inline-flex items-center gap-1 rounded bg-[#FF4655] px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-white">
                <Sparkles className="h-3 w-3" aria-hidden="true" />
                {TRIGGER_LABELS[primaryTrigger] ?? primaryTrigger}
              </span>
            )}
            <span className="rounded border border-[#262D3B] bg-[#1B202A] px-2 py-0.5 text-[11px] font-medium text-[#D1D5DB]">
              {generationLabel}
            </span>
            {isAi && explanation.cache_hit && (
              <span className="rounded border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[11px] text-sky-200">
                Precomputed{explanation.model_identifier ? ` · ${explanation.model_identifier}` : ""}
              </span>
            )}
          </div>

          <h2 className="text-lg font-semibold tracking-tight text-white sm:text-xl">
            {explanation.headline}
          </h2>
        </div>

        {state.lifecycle === "BUY_PHASE" &&
          state.playbackMode === "ORDINARY" &&
          !isLastNavigationRound(state) && (
            <button
              type="button"
              onClick={onNextRound}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#1B202A] px-3 py-1.5 text-xs font-medium text-[#F3F4F6] hover:border-[#FF4655]/60 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
            >
              <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
              Next Round ({Math.ceil(state.buyPhaseRemainingSeconds)}s)
            </button>
          )}
      </div>

      <p className="mt-3 text-sm leading-relaxed text-[#E5E7EB] sm:text-base">
        {explanation.explanation}
      </p>

      {/* Trigger-specific verified visual */}
      {advVisual && (
        <div className="mt-4 rounded-lg border border-[#262D3B] bg-[#0B0D12] p-3.5">
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#D1D5DB] tabular-nums">
            <span className="rounded bg-[#1B202A] px-2 py-1 font-semibold">
              {advVisual.peakLeaderTeamName} {advVisual.peakRatioLabel} lead
            </span>
            {advVisual.parityCountLabel && (
              <>
                <ArrowRight className="h-3.5 w-3.5 text-[#9CA3AF]" aria-hidden="true" />
                <span className="rounded bg-[#1B202A] px-2 py-1 font-semibold">
                  Parity {advVisual.parityCountLabel}
                </span>
              </>
            )}
            {advVisual.transferCountLabel && (
              <>
                <ArrowRight className="h-3.5 w-3.5 text-[#9CA3AF]" aria-hidden="true" />
                <span className="rounded bg-emerald-500/15 px-2 py-1 font-semibold text-emerald-300">
                  {advVisual.disadvantagedTeamName} {advVisual.transferCountLabel}
                </span>
              </>
            )}
            {advVisual.resurrectionAssisted && (
              <span className="rounded bg-amber-500/15 px-2 py-1 text-amber-200">
                Resurrection-assisted recovery
              </span>
            )}
            {advVisual.burstKillCount !== null && advVisual.burstDurationSeconds !== null && (
              <span className="ml-auto font-mono text-xs text-[#9CA3AF]">
                {advVisual.disadvantagedTeamName}: {advVisual.burstKillCount} unanswered in{" "}
                {advVisual.burstDurationSeconds.toFixed(2)}s
              </span>
            )}
          </div>
        </div>
      )}

      {clutchVisual && (
        <div className="mt-4 rounded-lg border border-[#262D3B] bg-[#0B0D12] p-3.5">
          <div className="flex flex-wrap items-center gap-3 text-xs tabular-nums">
            <span className="inline-flex items-center gap-1.5 rounded bg-[#FF4655]/15 px-2.5 py-1 font-semibold text-[#FF8A93]">
              <Trophy className="h-3.5 w-3.5" aria-hidden="true" />
              {clutchVisual.playerName} ({clutchVisual.teamName}) · {clutchVisual.defeatedLabel}
            </span>
            {clutchVisual.killsInClutch !== null && (
              <span className="inline-flex items-center gap-1 text-[#D1D5DB]">
                <Swords className="h-3.5 w-3.5 text-[#9CA3AF]" aria-hidden="true" />
                {clutchVisual.killsInClutch} eliminations during clutch
              </span>
            )}
            {clutchVisual.objectiveCompleted && (
              <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                Objective completed
              </span>
            )}
            {clutchVisual.resurrectionNote && (
              <span className="rounded bg-amber-500/15 px-2 py-0.5 text-amber-200">
                Resurrection context included
              </span>
            )}
          </div>
        </div>
      )}

      {ecoVisual && (
        <div className="mt-4 space-y-2 rounded-lg border border-[#262D3B] bg-[#0B0D12] p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs tabular-nums">
            <span className="inline-flex items-center gap-1.5 font-medium text-[#F3F4F6]">
              <Coins className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
              Starting Equipment Comparison (Weapon + Armor, Excl. Utility)
            </span>
            {ecoVisual.ratioValue !== null && (
              <span className="font-mono font-semibold text-emerald-300">
                Ratio: {ecoVisual.ratioValue.toFixed(3)}x
              </span>
            )}
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs tabular-nums">
            <div className="rounded border border-[#262D3B] bg-[#141820] px-3 py-2">
              <p className="text-[#9CA3AF]">Winner: {ecoVisual.winnerTeamName}</p>
              <p className="mt-0.5 font-mono text-sm font-semibold text-emerald-300">
                {formatCredits(ecoVisual.winnerEquipment)}
              </p>
            </div>
            <div className="rounded border border-[#262D3B] bg-[#141820] px-3 py-2">
              <p className="text-[#9CA3AF]">Opponent: {ecoVisual.loserTeamName}</p>
              <p className="mt-0.5 font-mono text-sm font-semibold text-[#F3F4F6]">
                {formatCredits(ecoVisual.loserEquipment)}
              </p>
            </div>
          </div>
        </div>
      )}

      {explanation.uncertainty_notice && (
        <p className="mt-3 rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
          {explanation.uncertainty_notice}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#262D3B] pt-3">
        <span className="text-xs text-[#9CA3AF] tabular-nums">
          Grounded in {explanation.supporting_fact_ids.length} verified{" "}
          {explanation.supporting_fact_ids.length === 1 ? "fact" : "facts"}
        </span>

        <button
          type="button"
          onClick={onOpenEvidence}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#1B202A] px-3 py-1.5 text-xs font-semibold text-[#F3F4F6] hover:border-[#FF4655]/60 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
        >
          <FileSearch className="h-3.5 w-3.5 text-[#FF4655]" aria-hidden="true" />
          View Evidence
        </button>
      </div>
    </section>
  );
}
