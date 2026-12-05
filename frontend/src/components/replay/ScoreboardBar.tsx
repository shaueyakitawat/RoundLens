"use client";

import { Clock, Shield, Swords } from "lucide-react";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayProgress } from "@/components/ui/ClayProgress";
import { getLifecycleLabel, getTeamPalette } from "@/lib/formatting/presentation";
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

  const clockLabel =
    state.timingMode === "ORDER_BASED_SIMULATION"
      ? "Simulated Order"
      : "Replay Clock (Capped)";

  const lifecycleLabel = getLifecycleLabel(state.lifecycle);
  const lifecycleTone =
    state.lifecycle === "ROUND_ACTIVE"
      ? "brand"
      : state.lifecycle === "BUY_PHASE" || state.lifecycle === "ROUND_COMPLETE"
        ? "positive"
        : "neutral";

  return (
    <section aria-label="Match scoreboard and playback status" className="clay-enter mb-5">
      <ClayCard variant="surface" padding="md" className="relative overflow-hidden">
        <div className="grid min-w-0 items-center gap-4 lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
          {/* Team A Side (Vanguard Blue) */}
          <div className="flex min-w-0 items-center justify-between gap-3 rounded-[20px] bg-white/75 px-4 py-3 shadow-[inset_0_2px_4px_rgba(255,255,255,0.92),0_8px_18px_-12px_rgba(45,85,184,0.22)] lg:justify-start">
            <div className="flex items-center gap-3">
              <span
                aria-hidden="true"
                className={`h-3.5 w-3.5 rounded-full ${paletteA.dotClass}`}
              />
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-display text-lg font-extrabold tracking-tight text-[#24233B] sm:text-xl">
                    {teamA?.name ?? "Team A"}
                  </span>
                  {state.roundStart ? (
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${paletteA.roleTintClass}`}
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
                </div>
                <div className="text-[11px] font-bold uppercase tracking-widest text-[#6C6684]">
                  {teamA?.short_name ?? "T1"}
                </div>
              </div>
            </div>
            <div
              className={`ml-auto hidden rounded-[14px] border px-3 py-1 font-mono text-xs font-bold sm:inline-flex ${paletteA.scorePillClass}`}
            >
              Active {state.currentActiveCounts[teamA?.team_id ?? ""] ?? "—"}
            </div>
          </div>

          {/* Center Score Bridge */}
          <div className="flex flex-col items-center gap-2 text-center">
            <div className="flex items-center gap-2.5">
              <span
                className={`inline-flex min-w-[3.1rem] items-center justify-center rounded-[18px] border px-3.5 py-1.5 font-display text-2xl font-extrabold tabular-nums shadow-[0_10px_20px_-10px_rgba(45,85,184,0.3),inset_0_2px_3px_rgba(255,255,255,0.95)] ${paletteA.scorePillClass}`}
              >
                {scoreA}
              </span>

              <div aria-label="Current score" className="sr-only">
                {scoreA}:{scoreB}
              </div>

              <span className="font-display text-base font-extrabold text-[#6C6684]" aria-hidden="true">
                vs
              </span>

              <span
                className={`inline-flex min-w-[3.1rem] items-center justify-center rounded-[18px] border px-3.5 py-1.5 font-display text-2xl font-extrabold tabular-nums shadow-[0_10px_20px_-10px_rgba(181,59,89,0.28),inset_0_2px_3px_rgba(255,255,255,0.95)] ${paletteB.scorePillClass}`}
              >
                {scoreB}
              </span>
            </div>

            <div className="flex flex-wrap items-center justify-center gap-1.5">
              <ClayChip tone="neutral">
                {currentMapName} · Round {state.roundNumber} ({navPos.index}/{navPos.total})
              </ClayChip>
              <ClayChip tone={lifecycleTone}>{lifecycleLabel}</ClayChip>
            </div>
          </div>

          {/* Team B Side (Citadel Coral) */}
          <div className="flex min-w-0 items-center justify-between gap-3 rounded-[20px] bg-white/75 px-4 py-3 shadow-[inset_0_2px_4px_rgba(255,255,255,0.92),0_8px_18px_-12px_rgba(181,59,89,0.2)] lg:flex-row-reverse">
            <div className="flex items-center gap-3 lg:flex-row-reverse lg:text-right">
              <span
                aria-hidden="true"
                className={`h-3.5 w-3.5 rounded-full ${paletteB.dotClass}`}
              />
              <div>
                <div className="flex items-center gap-2 lg:flex-row-reverse">
                  <span className="font-display text-lg font-extrabold tracking-tight text-[#24233B] sm:text-xl">
                    {teamB?.name ?? "Team B"}
                  </span>
                  {state.roundStart ? (
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${paletteB.roleTintClass}`}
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
                </div>
                <div className="text-[11px] font-bold uppercase tracking-widest text-[#6C6684]">
                  {teamB?.short_name ?? "T2"}
                </div>
              </div>
            </div>
            <div
              className={`mr-auto hidden rounded-[14px] border px-3 py-1 font-mono text-xs font-bold sm:inline-flex ${paletteB.scorePillClass}`}
            >
              Active {state.currentActiveCounts[teamB?.team_id ?? ""] ?? "—"}
            </div>
          </div>
        </div>

        {/* Lower Status & Event Cursor Strip */}
        <div className="mt-3.5 flex flex-col gap-2 border-t border-[#E4DFF2] pt-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#615D78]">
            <ClayChip tone="neutral">
              <Clock className="h-3 w-3 text-[#7856E8]" aria-hidden="true" />
              <span>
                {state.speed}x · {clockLabel}
              </span>
            </ClayChip>
            <span className="font-mono text-xs font-semibold text-[#615D78] tabular-nums">
              Event {state.displayedCursor}/{state.totalCompetitiveEvents}
            </span>
          </div>

          <div className="flex items-center gap-3 sm:w-56">
            <ClayProgress
              value={state.displayedCursor}
              max={Math.max(1, state.totalCompetitiveEvents)}
              barColorClass="bg-gradient-to-r from-[#7856E8] to-[#5E8AF0]"
              label="Round event cursor progress"
            />
          </div>
        </div>
      </ClayCard>
    </section>
  );
}
