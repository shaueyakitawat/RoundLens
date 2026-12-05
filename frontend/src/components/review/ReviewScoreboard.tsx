"use client";

import { CheckCircle2, Flag, Shield, Swords } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import { getTeamPalette } from "@/lib/formatting/presentation";
import type { RoundReviewMapDetailDto, RoundReviewRoundDto } from "@/types/api";

interface ReviewScoreboardProps {
  mapDetail: RoundReviewMapDetailDto;
  round: RoundReviewRoundDto;
}

function formatEndingReason(reason?: string | null): string {
  switch ((reason ?? "").toUpperCase()) {
    case "ELIMINATION":
      return "Elimination";
    case "DEFUSE":
    case "DEFUSED":
    case "SPIKE_DEFUSE":
      return "Spike defused";
    case "DETONATE":
    case "DETONATED":
      return "Spike detonated";
    case "TIME_EXPIRED":
      return "Time expired";
    default:
      return reason ? reason.replaceAll("_", " ").toLowerCase() : "Outcome unavailable";
  }
}

export function ReviewScoreboard({ mapDetail, round }: ReviewScoreboardProps) {
  const teamA = mapDetail.teams[0];
  const teamB = mapDetail.teams[1] ?? mapDetail.teams[0];
  const paletteA = getTeamPalette(teamA, 0);
  const paletteB = getTeamPalette(teamB, 1);

  const beforeA = teamA ? (round.score_before[teamA.team_id] ?? 0) : 0;
  const beforeB = teamB ? (round.score_before[teamB.team_id] ?? 0) : 0;
  const afterA = teamA ? (round.score_after[teamA.team_id] ?? 0) : 0;
  const afterB = teamB ? (round.score_after[teamB.team_id] ?? 0) : 0;

  const finalA = teamA ? (mapDetail.final_score[teamA.team_id] ?? 0) : 0;
  const finalB = teamB ? (mapDetail.final_score[teamB.team_id] ?? 0) : 0;

  const isTeamAAtk = round.attacking_team_id === teamA?.team_id;
  const isTeamBAtk = round.attacking_team_id === teamB?.team_id;

  const winnerTeam = mapDetail.teams.find((t) => t.team_id === round.winner_team_id);
  const endingLabel = formatEndingReason(round.ending_reason);

  return (
    <section
      aria-label="Professional match scoreboard and round result"
      className="clay-card px-4 py-3.5 sm:px-6 sm:py-4"
    >
      <div className="grid min-w-0 items-center gap-4 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
        {/* Team A (Abstract lettermark only, zero logos) */}
        <div className="flex min-w-0 items-center justify-between gap-3 md:justify-start">
          <div className="flex min-w-0 items-center gap-3">
            <div
              aria-hidden="true"
              className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-[13px] font-display text-lg font-extrabold shadow-xs ${paletteA.avatarBadgeClass}`}
            >
              {(teamA?.short_name ?? teamA?.name ?? "A").slice(0, 1)}
            </div>
            <div className="min-w-0">
              <div className="truncate font-display text-lg font-extrabold tracking-tight text-[#20232D] sm:text-xl">
                {teamA?.name ?? "Team A"}
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[#555B66]">
                {round.attacking_team_id || round.defending_team_id ? (
                  <span
                    className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${paletteA.roleTintClass}`}
                  >
                    {isTeamAAtk ? (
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
                {round.winner_team_id === teamA?.team_id ? (
                  <span className="inline-flex items-center gap-1 font-semibold text-[#185941]">
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    <span>Round winner</span>
                  </span>
                ) : null}
              </div>
            </div>
          </div>
        </div>

        {/* Center Dominant Score After Round + Before & Map Final Distinction */}
        <div className="flex flex-col items-center gap-2 text-center">
          <div className="flex items-center gap-3 sm:gap-4">
            <span
              className={`inline-flex min-w-[3.4rem] items-center justify-center rounded-[16px] border px-3.5 py-2 font-display text-[38px] font-extrabold leading-none tabular-nums shadow-[0_6px_14px_-6px_rgba(34,67,156,0.22),inset_0_2px_3px_rgba(255,255,255,0.9)] sm:min-w-[4.25rem] sm:px-4 sm:py-2.5 sm:text-[52px] ${paletteA.scorePillClass}`}
            >
              {afterA}
            </span>

            <div aria-label="Score after round" className="sr-only">
              {afterA}:{afterB}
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
              {afterB}
            </span>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-[#555B66]">
            <span className="font-display font-bold text-[#20232D]">
              Round {round.round_number} of {mapDetail.rounds.length}
            </span>
            <span aria-hidden="true">·</span>
            <span>{mapDetail.map_name}</span>
            <ClayChip tone="neutral">
              <Flag className="h-3 w-3" aria-hidden="true" />
              <span>
                {winnerTeam ? `${winnerTeam.name} won` : "Winner unknown"} · {endingLabel}
              </span>
            </ClayChip>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3 text-[11px] text-[#555B66] tabular-nums">
            <span>
              Round transition: {beforeA}–{beforeB} → {afterA}–{afterB}
            </span>
            <span aria-hidden="true">·</span>
            <span className="font-semibold text-[#20232D]">
              Completed map final score: {teamA?.name} {finalA}–{finalB} {teamB?.name}
            </span>
          </div>
        </div>

        {/* Team B */}
        <div className="flex min-w-0 items-center justify-between gap-3 md:justify-end">
          <div className="flex min-w-0 items-center gap-3 md:flex-row-reverse md:text-right">
            <div
              aria-hidden="true"
              className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-[13px] font-display text-lg font-extrabold shadow-xs ${paletteB.avatarBadgeClass}`}
            >
              {(teamB?.short_name ?? teamB?.name ?? "B").slice(0, 1)}
            </div>
            <div className="min-w-0">
              <div className="truncate font-display text-lg font-extrabold tracking-tight text-[#20232D] sm:text-xl">
                {teamB?.name ?? "Team B"}
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-[#555B66] md:justify-end">
                {round.attacking_team_id || round.defending_team_id ? (
                  <span
                    className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${paletteB.roleTintClass}`}
                  >
                    {isTeamBAtk ? (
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
                {round.winner_team_id === teamB?.team_id ? (
                  <span className="inline-flex items-center gap-1 font-semibold text-[#185941]">
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    <span>Round winner</span>
                  </span>
                ) : null}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
