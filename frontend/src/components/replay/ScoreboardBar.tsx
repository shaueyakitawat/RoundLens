"use client";

import { Clock, Shield, Swords } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import {
  getLifecycleLabel,
  getTeamPalette,
  getTimingModeLabel,
} from "@/lib/formatting/presentation";
import { getNavigationPosition, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto } from "@/types/api";

interface ScoreboardBarProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
}

export function ScoreboardBar({ matchDetail, state }: ScoreboardBarProps) {
  const teamA = matchDetail.teams[0];
  const teamB = matchDetail.teams[1] ?? matchDetail.teams[0];
  const paletteA = getTeamPalette(teamA, 0);
  const paletteB = getTeamPalette(teamB, 1);

  const showScoreAfter =
    state.completedAnalysis?.availability_status === "READY" &&
    state.completedAnalysis.score_after != null;

  const displayedScores = showScoreAfter
    ? (state.completedAnalysis?.score_after ?? {})
    : (state.roundStart?.score_before ?? {});

  const scoreA = teamA ? (displayedScores[teamA.team_id] ?? 0) : 0;
  const scoreB = teamB ? (displayedScores[teamB.team_id] ?? 0) : 0;

  const isTeamAAttacking = state.roundStart?.attacking_team_id === teamA?.team_id;
  const isTeamBAttacking = state.roundStart?.attacking_team_id === teamB?.team_id;

  const navPos = getNavigationPosition(state);
  const currentMapName =
    matchDetail.maps.find((m) => m.map_id === state.mapId)?.map_name ??
    matchDetail.maps[0]?.map_name ??
    "Haven";

  const clockLabel = getTimingModeLabel(state.timingMode);
  const lifecycleLabel = getLifecycleLabel(state.lifecycle);
  const lifecycleTone =
    state.lifecycle === "ROUND_ACTIVE"
      ? "brand"
      : state.lifecycle === "BUY_PHASE" || state.lifecycle === "ROUND_COMPLETE"
        ? "positive"
        : "neutral";

  const activeA = state.currentActiveCounts[teamA?.team_id ?? ""];
  const activeB = state.currentActiveCounts[teamB?.team_id ?? ""];

  return (
    <section
      aria-label="Match scoreboard and playback status"
      className="clay-card px-4 py-3.5 sm:px-6 sm:py-4"
    >
      <div className="grid min-w-0 items-center gap-4 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
        {/* Team A (Vanguard Blue) */}
        <div className="flex min-w-0 items-center justify-between gap-3 md:justify-start">
          <div className="flex min-w-0 items-center gap-3">
            <div
              aria-hidden="true"
              className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-[13px] font-display text-lg font-extrabold shadow-xs ${paletteA.avatarBadgeClass}`}
            >
              {(teamA?.short_name ?? teamA?.name ?? "V").slice(0, 1)}
            </div>
            <div className="min-w-0">
              <div className="truncate font-display text-lg font-extrabold tracking-tight text-[#20232D] sm:text-xl">
                {teamA?.name ?? "Vanguard"}
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[#555B66]">
                {state.roundStart ? (
                  <span
                    className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${paletteA.roleTintClass}`}
                  >
                    {isTeamAAttacking ? (
                      <>
                        <Swords className="h-3 w-3" aria-hidden="true" />
                        <span>ATK</span>
                      </>
                    ) : (
                      <>
                        <Shield className="h-3 w-3" aria-hidden="true" />
                        <span>DEF</span>
                      </>
                    )}
                  </span>
                ) : null}
                <span className="tabular-nums">
                  {activeA === null || activeA === undefined
                    ? "Active unavailable"
                    : `${activeA} active`}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Center Dominant Score Presentation */}
        <div className="flex flex-col items-center gap-2 text-center">
          <div className="flex items-center gap-3 sm:gap-4">
            <span
              className={`inline-flex min-w-[3.4rem] items-center justify-center rounded-[16px] border px-3.5 py-2 font-display text-[38px] font-extrabold leading-none tabular-nums shadow-[0_6px_14px_-6px_rgba(34,67,156,0.22),inset_0_2px_3px_rgba(255,255,255,0.9)] sm:min-w-[4.25rem] sm:px-4 sm:py-2.5 sm:text-[52px] ${paletteA.scorePillClass}`}
            >
              {scoreA}
            </span>

            {/* Preserves exact "A:B" score readout for screen readers & assertions */}
            <div aria-label="Current score" className="sr-only">
              {scoreA}:{scoreB}
            </div>

            <span
              aria-hidden="true"
              className="font-display text-2xl font-bold text-[#737985] sm:text-3xl"
            >
              :
            </span>

            <span
              className={`inline-flex min-w-[3.4rem] items-center justify-center rounded-[16px] border px-3.5 py-2 font-display text-[38px] font-extrabold leading-none tabular-nums shadow-[0_6px_14px_-6px_rgba(150,51,75,0.2),inset_0_2px_3px_rgba(255,255,255,0.9)] sm:min-w-[4.25rem] sm:px-4 sm:py-2.5 sm:text-[52px] ${paletteB.scorePillClass}`}
            >
              {scoreB}
            </span>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-[#555B66]">
            <span className="font-display font-bold text-[#20232D]">
              Round {state.roundNumber} of {navPos.total}
            </span>
            <span aria-hidden="true">·</span>
            <span>{currentMapName}</span>
            <ClayChip tone={lifecycleTone}>{lifecycleLabel}</ClayChip>
            <span className="inline-flex items-center gap-1 text-xs text-[#737985]">
              <Clock className="h-3 w-3" aria-hidden="true" />
              <span>{clockLabel}</span>
            </span>
          </div>
        </div>

        {/* Team B (Citadel Coral) */}
        <div className="flex min-w-0 items-center justify-between gap-3 md:justify-end">
          <div className="flex min-w-0 items-center gap-3 md:flex-row-reverse md:text-right">
            <div
              aria-hidden="true"
              className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-[13px] font-display text-lg font-extrabold shadow-xs ${paletteB.avatarBadgeClass}`}
            >
              {(teamB?.short_name ?? teamB?.name ?? "C").slice(0, 1)}
            </div>
            <div className="min-w-0">
              <div className="truncate font-display text-lg font-extrabold tracking-tight text-[#20232D] sm:text-xl">
                {teamB?.name ?? "Citadel"}
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[#555B66] md:justify-end">
                {state.roundStart ? (
                  <span
                    className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${paletteB.roleTintClass}`}
                  >
                    {isTeamBAttacking ? (
                      <>
                        <Swords className="h-3 w-3" aria-hidden="true" />
                        <span>ATK</span>
                      </>
                    ) : (
                      <>
                        <Shield className="h-3 w-3" aria-hidden="true" />
                        <span>DEF</span>
                      </>
                    )}
                  </span>
                ) : null}
                <span className="tabular-nums">
                  {activeB === null || activeB === undefined
                    ? "Active unavailable"
                    : `${activeB} active`}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
