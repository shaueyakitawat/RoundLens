"use client";

import {
  AlertTriangle,
  ArrowRight,
  Award,
  CheckCircle2,
  Coins,
  FileSearch,
  HeartPulse,
  Lock,
  RefreshCw,
  ShieldAlert,
  SkipForward,
  Sparkles,
} from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayProgress } from "@/components/ui/ClayProgress";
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
  const hasNext = !isLastNavigationRound(state);

  // Normal round silence: NO insight heading and NO generic AI filler
  if (explanation?.delivery_status === "SILENT_NORMAL_ROUND") {
    return (
      <section
        aria-label="Round review status"
        className="clay-enter mb-5 flex flex-wrap items-center justify-between gap-3 rounded-[22px] border border-white/80 bg-[#F4F1FC] px-4 py-3 text-xs text-[#615D78] shadow-[inset_0_2px_4px_rgba(255,255,255,0.9),0_10px_20px_-14px_rgba(56,48,96,0.18)]"
      >
        <div className="flex items-center gap-2.5">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#C7F1E2] text-[#175F4A]">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <span className="font-medium text-[#24233B]">
            Round {state.roundNumber} concluded normally — RoundLens stays quiet during routine
            rounds.
          </span>
        </div>

        {state.lifecycle === "BUY_PHASE" && hasNext ? (
          <ClayButton variant="soft" size="xs" onClick={onNextRound}>
            <SkipForward className="h-3 w-3" aria-hidden="true" />
            <span>Next Round</span>
          </ClayButton>
        ) : null}
      </section>
    );
  }

  if (state.explanationError && !explanation) {
    return (
      <div className="mb-5">
        <StatusBanner error={state.explanationError} onRetry={onRetryExplanation} />
      </div>
    );
  }

  if (!explanation) {
    return (
      <ClayCard
        variant="surface"
        padding="md"
        className="clay-enter mb-5 flex flex-wrap items-center justify-between gap-3"
      >
        <span className="text-sm text-[#615D78]">
          {analysis
            ? `Round ${state.roundNumber} settled. Preparing contextual explanation…`
            : `Settling Round ${state.roundNumber}…`}
        </span>
        <ClayButton variant="secondary" size="sm" onClick={onRetryExplanation}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Retry</span>
        </ClayButton>
      </ClayCard>
    );
  }

  if (explanation.delivery_status === "BLOCKED_BY_PERMISSION") {
    return (
      <ClayCard
        variant="surface"
        padding="md"
        className="clay-enter mb-5 border-[#F8D89B] bg-[#FFF8EB]"
      >
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[13px] bg-[#FAE1AF] text-[#7A4C0E]">
            <Lock className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="font-display text-sm font-extrabold text-[#24233B]">
              Explanation Blocked by Data Permissions
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[#615D78]">
              {explanation.explanation ??
                "Restricted match data cannot be processed without explicit permission."}
            </p>
          </div>
        </div>
      </ClayCard>
    );
  }

  if (explanation.delivery_status === "ABSTAINED") {
    return (
      <ClayCard
        variant="surface"
        padding="md"
        className="clay-enter mb-5 border-[#F8D89B] bg-gradient-to-br from-[#FFFDF7] to-[#FFF5E2]"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[13px] bg-[#FAE1AF] text-[#7A4C0E]">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="font-display text-sm font-extrabold text-[#24233B]">
                Insufficient Grounded Evidence — Abstained
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-[#615D78]">
                {explanation.explanation ??
                  "Telemetry limitations prevent a verified explanation for why this round turned."}
              </p>
              {explanation.uncertainty_notice ? (
                <p className="mt-1.5 text-xs font-medium text-[#7A4C0E]">
                  {explanation.uncertainty_notice}
                </p>
              ) : null}
            </div>
          </div>

          {analysis?.evidence_available ? (
            <ClayButton variant="secondary" size="sm" onClick={onOpenEvidence}>
              <FileSearch className="h-3.5 w-3.5 text-[#7856E8]" aria-hidden="true" />
              <span>View Evidence</span>
            </ClayButton>
          ) : null}
        </div>
      </ClayCard>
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
      className="clay-insight clay-enter mb-5 p-5 sm:p-6"
    >
      {/* Provenance & Trigger Badge Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <ClayChip tone={isAi ? "brand" : "positive"}>
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            <span>
              {isAi
                ? "AI-planned · grounded evidence"
                : "Verified summary · deterministic fallback"}
            </span>
          </ClayChip>

          {explanation.cache_hit ? <ClayChip tone="neutral">Precomputed</ClayChip> : null}

          {explanation.primary_trigger ? (
            <ClayChip tone="positive">
              {TRIGGER_LABELS[explanation.primary_trigger] ?? explanation.primary_trigger}
            </ClayChip>
          ) : null}
        </div>

        <span className="font-mono text-xs font-semibold text-[#6C6684]">
          Round {state.roundNumber} · {explanation.source_label}
        </span>
      </div>

      {/* Headline + Grounded Prose */}
      <h2 className="mt-3.5 font-display text-xl font-extrabold leading-snug tracking-tight text-[#24233B] sm:text-2xl">
        {explanation.headline}
      </h2>

      <p className="mt-2 text-sm leading-relaxed text-[#4E4A66] sm:text-[15px]">
        {explanation.explanation}
      </p>

      {/* Fact-Grounded Visual Module */}
      {hasRichVisual ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {/* Advantage Reversal Progression (Consistent Recovering-Team Orientation) */}
          {reversalVisual && normalizedReversal ? (
            <div
              className={`rounded-[20px] border border-white/90 bg-white/85 p-3.5 shadow-[0_10px_20px_-12px_rgba(56,48,96,0.16),inset_0_2px_3px_rgba(255,255,255,0.95)] ${
                !clutchVisual && !economyVisual ? "sm:col-span-2" : ""
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#5335B8]">
                  Advantage Reversal · {normalizedReversal.peakLeaderStatement}
                </div>
                <ClayChip tone="neutral" className="text-[10px]">
                  {normalizedReversal.recoveringTeamName} perspective
                </ClayChip>
              </div>

              <div className="mt-2.5 grid grid-cols-3 gap-2">
                {normalizedReversal.stages.map((stage, idx) => {
                  const stageToneClass =
                    stage.tone === "deficit"
                      ? "bg-[#FFF2F5] border-[#F9DCE5] text-[#A22B4A]"
                      : stage.tone === "parity"
                        ? "bg-[#F3F0FC] border-[#E0D7FA] text-[#4C4766]"
                        : "bg-[#ECFBF5] border-[#B8EBD8] text-[#175F4A]";
                  return (
                    <div
                      key={`${stage.label}-${idx}`}
                      className={`rounded-[14px] border px-2.5 py-2 text-center shadow-[inset_0_1.5px_2px_rgba(255,255,255,0.85)] ${stageToneClass}`}
                    >
                      <div className="text-[10px] font-bold uppercase tracking-wider opacity-80">
                        {stage.label}
                      </div>
                      <div className="mt-0.5 font-mono text-base font-extrabold tabular-nums">
                        {stage.countText}
                      </div>
                      <div className="mt-0.5 text-[10px] font-medium leading-tight opacity-85">
                        {stage.sublabel}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="mt-2.5 flex flex-wrap items-center gap-2">
                {reversalVisual.burstKillCount != null &&
                reversalVisual.burstDurationSeconds != null ? (
                  <ClayChip tone="brand">
                    {reversalVisual.burstKillCount} kills in{" "}
                    {reversalVisual.burstDurationSeconds.toFixed(1)}s burst
                  </ClayChip>
                ) : null}
                {reversalVisual.resurrectionAssisted ? (
                  <ClayChip tone="positive">
                    <HeartPulse className="h-3 w-3" aria-hidden="true" />
                    <span>Resurrection-assisted recovery</span>
                  </ClayChip>
                ) : null}
              </div>
            </div>
          ) : null}

          {/* Clutch 1vN Visual */}
          {clutchVisual ? (
            <div className="rounded-[20px] border border-white/90 bg-white/85 p-3.5 shadow-[0_10px_20px_-12px_rgba(56,48,96,0.16),inset_0_2px_3px_rgba(255,255,255,0.95)]">
              <div className="flex items-center justify-between gap-2 text-[11px] font-bold uppercase tracking-wider text-[#5335B8]">
                <span className="flex items-center gap-1.5">
                  <Award className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Clutch Sequence</span>
                </span>
                <span className="font-mono text-xs font-extrabold text-[#175F4A]">
                  {clutchVisual.defeatedLabel}
                </span>
              </div>

              <div className="mt-2">
                <div className="font-display text-sm font-extrabold text-[#24233B]">
                  {clutchVisual.playerName}
                  {clutchVisual.teamName ? ` (${clutchVisual.teamName})` : ""}
                </div>
                <div className="mt-0.5 text-xs text-[#615D78]">
                  {clutchVisual.defeatedLabel} clutch · {clutchVisual.killsInClutch} eliminations
                </div>
              </div>

              <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                {clutchVisual.objectiveCompleted ? (
                  <ClayChip tone="positive">
                    Objective Completed · {clutchVisual.endingReason ?? "Verified"}
                  </ClayChip>
                ) : (
                  <ClayChip tone="neutral">Objective not completed</ClayChip>
                )}
                {clutchVisual.resurrectionNote ? (
                  <ClayChip tone="brand">
                    <HeartPulse className="h-3 w-3" aria-hidden="true" />
                    <span>Resurrection-assisted recovery</span>
                  </ClayChip>
                ) : null}
              </div>
            </div>
          ) : null}

          {/* Economy Comparison Visual (Strict Team Colors & Genuine 0 cr Empty Bar) */}
          {economyVisual ? (
            (() => {
              const winnerPalette = resolveTeamPaletteByName(economyVisual.winnerTeamName, 0);
              const loserPalette = resolveTeamPaletteByName(economyVisual.loserTeamName, 1);
              return (
                <div
                  className={`rounded-[20px] border border-white/90 bg-white/85 p-3.5 shadow-[0_10px_20px_-12px_rgba(56,48,96,0.16),inset_0_2px_3px_rgba(255,255,255,0.95)] ${
                    !reversalVisual && !clutchVisual ? "sm:col-span-2" : ""
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-bold uppercase tracking-wider text-[#5335B8]">
                    <span className="flex items-center gap-1.5">
                      <Coins className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Starting Equipment Comparison</span>
                    </span>
                    <div className="flex items-center gap-2 font-mono text-[11px] font-semibold text-[#615D78]">
                      <span>Ratio {economyVisual.ratioValue.toFixed(2)}x</span>
                      <span>Disparity {formatCredits(Math.abs(economyVisual.disparityValue))}</span>
                    </div>
                  </div>

                  <div className="mt-2.5 space-y-2.5 text-xs">
                    <div>
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            aria-hidden="true"
                            className={`h-2.5 w-2.5 rounded-full ${winnerPalette.dotClass}`}
                          />
                          <span className="font-bold text-[#24233B]">
                            {economyVisual.winnerTeamName}
                          </span>
                          <ClayChip tone="positive" className="text-[10px]">
                            Won Round
                          </ClayChip>
                        </div>
                        <span className="font-mono font-bold text-[#24233B] tabular-nums">
                          {formatCredits(economyVisual.winnerEquipment)}
                        </span>
                      </div>
                      <ClayProgress
                        value={economyVisual.winnerEquipment}
                        max={maxEq}
                        barColorClass={winnerPalette.barClass}
                        label={`${economyVisual.winnerTeamName} starting equipment`}
                      />
                    </div>

                    <div>
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            aria-hidden="true"
                            className={`h-2.5 w-2.5 rounded-full ${loserPalette.dotClass}`}
                          />
                          <span className="font-bold text-[#24233B]">
                            {economyVisual.loserTeamName}
                          </span>
                          <ClayChip tone="neutral" className="text-[10px]">
                            Lost Round
                          </ClayChip>
                        </div>
                        <span className="font-mono font-semibold text-[#615D78] tabular-nums">
                          {formatCredits(economyVisual.loserEquipment)}
                        </span>
                      </div>
                      <ClayProgress
                        value={economyVisual.loserEquipment}
                        max={maxEq}
                        barColorClass={loserPalette.barClass}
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
        <div className="mt-3.5 grid gap-2.5 sm:grid-cols-2">
          <div className="rounded-[18px] bg-white/80 px-3.5 py-2.5 shadow-[inset_0_1.5px_3px_rgba(255,255,255,0.9)]">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6C6684]">
              {teamA?.name ?? "Team A"} Starting Credits
            </div>
            <div className="mt-0.5 font-mono text-sm font-bold text-[#24233B] tabular-nums">
              {formatOptionalCredits(fallbackEqA)}
            </div>
          </div>
          <div className="rounded-[18px] bg-white/80 px-3.5 py-2.5 shadow-[inset_0_1.5px_3px_rgba(255,255,255,0.9)]">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6C6684]">
              {teamB?.name ?? "Team B"} Starting Credits
            </div>
            <div className="mt-0.5 font-mono text-sm font-bold text-[#24233B] tabular-nums">
              {formatOptionalCredits(fallbackEqB)}
            </div>
          </div>
        </div>
      )}

      {/* Subtle Limited-Evidence Disclosure */}
      {explanation.uncertainty_notice ? (
        <div className="mt-3.5 flex items-start gap-2 rounded-[16px] border border-[#F8D89B]/90 bg-[#FFF7E8] px-3.5 py-2 text-xs text-[#7A4C0E]">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{explanation.uncertainty_notice}</span>
        </div>
      ) : null}

      {/* Evidence Drawer CTA & Trust Footer */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#DED8F0]/80 pt-3.5">
        <div className="flex flex-wrap items-center gap-2">
          {analysis?.evidence_available !== false ? (
            <ClayButton variant="primary" size="md" onClick={onOpenEvidence}>
              <FileSearch className="h-4 w-4" aria-hidden="true" />
              <span>View Evidence</span>
            </ClayButton>
          ) : null}
          <span className="text-xs font-medium text-[#615D78]">
            Supporting facts ({explanation.supporting_fact_ids.length}) · Events (
            {explanation.supporting_event_ids.length})
          </span>
        </div>

        {state.lifecycle === "BUY_PHASE" && hasNext ? (
          <ClayButton variant="soft" size="sm" onClick={onNextRound}>
            <span>Next Round</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </ClayButton>
        ) : null}
      </div>
    </section>
  );
}
