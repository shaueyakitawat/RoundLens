"use client";

import { Clock, Shield, Swords } from "lucide-react";
import { getNavigationPosition, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto } from "@/types/api";

interface ScoreboardBarProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
}

const LIFECYCLE_LABELS: Record<ReplayMachineState["lifecycle"], string> = {
  LOADING: "Loading Round",
  READY: "Pre-Round Ready",
  ROUND_ACTIVE: "Active Playback",
  ROUND_COMPLETE: "Round Decided",
  BUY_PHASE: "Buy-Phase Review",
  MATCH_COMPLETE: "Replay Complete",
  ERROR: "Replay Error",
};

export function ScoreboardBar({ matchDetail, state }: ScoreboardBarProps) {
  const teamA = matchDetail.teams[0];
  const teamB = matchDetail.teams[1] ?? matchDetail.teams[0];
  const mapName = matchDetail.maps[0]?.map_name ?? "Map";
  const navPos = getNavigationPosition(state);

  const showScoreAfter =
    state.completedAnalysis?.availability_status === "READY" &&
    state.completedAnalysis.score_after != null;

  const scores = showScoreAfter
    ? state.completedAnalysis?.score_after ?? {}
    : state.roundStart?.score_before ?? {};

  const scoreA = scores[teamA.team_id];
  const scoreB = scores[teamB.team_id];

  const atkId = state.roundStart?.attacking_team_id;
  const defId = state.roundStart?.defending_team_id;

  const renderRoleBadge = (teamId: string) => {
    if (atkId === teamId) {
      return (
        <span className="inline-flex items-center gap-1 rounded bg-[#FF4655]/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#FF8A93]">
          <Swords className="h-2.5 w-2.5" aria-hidden="true" />
          ATK
        </span>
      );
    }
    if (defId === teamId) {
      return (
        <span className="inline-flex items-center gap-1 rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sky-300">
          <Shield className="h-2.5 w-2.5" aria-hidden="true" />
          DEF
        </span>
      );
    }
    return null;
  };

  return (
    <section
      aria-label="Match scoreboard and playback status"
      className="rounded-xl border border-[#262D3B] bg-[#141820] p-4"
    >
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        {/* Teams & Score */}
        <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-start sm:gap-5">
          <div className="flex items-center gap-2.5">
            <div className="h-7 w-1 rounded-full bg-[#2DD4BF]" aria-hidden="true" />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-[#F3F4F6] sm:text-base">
                  {teamA.name}
                </span>
                {renderRoleBadge(teamA.team_id)}
              </div>
              {teamA.short_name && (
                <p className="text-[11px] text-[#9CA3AF]">{teamA.short_name}</p>
              )}
            </div>
          </div>

          <div
            aria-label="Current score"
            className="flex items-center gap-2 rounded-lg border border-[#262D3B] bg-[#1B202A] px-3.5 py-1.5 font-mono text-lg font-bold tabular-nums text-white"
          >
            <span className="text-[#2DD4BF]">{scoreA ?? "–"}</span>
            <span className="text-xs font-normal text-[#9CA3AF]">:</span>
            <span className="text-[#38BDF8]">{scoreB ?? "–"}</span>
          </div>

          <div className="flex items-center gap-2.5">
            <div>
              <div className="flex items-center gap-2">
                {renderRoleBadge(teamB.team_id)}
                <span className="text-sm font-semibold text-[#F3F4F6] sm:text-base">
                  {teamB.name}
                </span>
              </div>
              {teamB.short_name && (
                <p className="text-right text-[11px] text-[#9CA3AF]">
                  {teamB.short_name}
                </p>
              )}
            </div>
            <div className="h-7 w-1 rounded-full bg-[#38BDF8]" aria-hidden="true" />
          </div>
        </div>

        {/* Round, Map, Phase, Timing, Cursor */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-1 font-medium text-[#F3F4F6] tabular-nums">
            {mapName} · Round {state.roundNumber} ({navPos.index}/{navPos.total})
          </span>

          <span
            className={`rounded-md px-2.5 py-1 font-semibold ${
              state.lifecycle === "BUY_PHASE"
                ? "bg-emerald-500/15 text-emerald-300"
                : state.lifecycle === "ROUND_ACTIVE"
                ? "bg-[#FF4655]/15 text-[#FF8A93]"
                : "bg-[#1B202A] text-[#D1D5DB]"
            }`}
          >
            {LIFECYCLE_LABELS[state.lifecycle]}
            {state.isPaused ? " · Paused" : ""}
            {state.isBuffering ? " · Buffering" : ""}
          </span>

          <span
            title={
              state.timingMode === "RECORDED_TIMESTAMPS"
                ? "Paced from recorded offsets (long gaps capped for readability)."
                : "Timestamps unavailable; paced using simulated order intervals."
            }
            className="inline-flex items-center gap-1 rounded-md border border-[#262D3B] bg-[#0B0D12] px-2.5 py-1 text-[#9CA3AF] tabular-nums"
          >
            <Clock className="h-3 w-3" aria-hidden="true" />
            {state.timingMode === "RECORDED_TIMESTAMPS"
              ? `${state.speed}x · Replay Clock (Capped)`
              : `${state.speed}x · Simulated Order`}
          </span>

          <span className="rounded-md border border-[#262D3B] bg-[#0B0D12] px-2.5 py-1 font-mono text-[#D1D5DB] tabular-nums">
            Event {state.displayedCursor}/{state.totalCompetitiveEvents}
          </span>
        </div>
      </div>
    </section>
  );
}
