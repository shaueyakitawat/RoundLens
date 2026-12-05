"use client";

import { AlertTriangle, CheckCircle2, Lock, ShieldAlert, Users } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import { getTeamPalette } from "@/lib/formatting/presentation";
import type { RoundReviewMapDetailDto, RoundReviewMatchSummaryDto } from "@/types/api";

interface ReviewCapabilitiesProps {
  mapDetail: RoundReviewMapDetailDto;
  summary?: RoundReviewMatchSummaryDto | null;
}

export function ReviewCapabilities({ mapDetail, summary }: ReviewCapabilitiesProps) {
  const teamA = mapDetail.teams[0];
  const teamB = mapDetail.teams[1] ?? mapDetail.teams[0];
  const paletteA = getTeamPalette(teamA, 0);
  const paletteB = getTeamPalette(teamB, 1);

  const renderTeamRoster = (
    team: typeof teamA,
    palette: typeof paletteA
  ) => {
    if (!team) return null;
    const members = mapDetail.roster.filter((p) => p.team_id === team.team_id);
    return (
      <div className="rounded-[16px] border border-[#E3E4E0] bg-white p-4">
        <div className="flex items-center justify-between gap-2 border-b border-[#EFEFED] pb-2.5">
          <div className="flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${palette.dotClass}`} />
            <h3 className="font-display text-sm font-bold text-[#20232D]">{team.name}</h3>
          </div>
          <span className="text-xs text-[#555B66]">Agents only</span>
        </div>

        <ul className="mt-2.5 divide-y divide-[#EFEFED]">
          {members.map((player) => (
            <li
              key={player.player_id}
              className="flex items-center justify-between gap-3 py-2 text-sm"
            >
              <span className="font-semibold text-[#20232D]">{player.display_name}</span>
              <span className="rounded-md bg-[#F3F3F0] px-2 py-0.5 text-xs font-medium capitalize text-[#555B66]">
                {player.agent_name ?? "Agent unknown"}
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  };

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 lg:items-start">
      {/* Match Roster (Verified Player Names & Agents Only — No Alive/Weapon/Health/Position Telemetry) */}
      <section
        aria-label="Verified professional match roster"
        className="clay-card p-4 sm:p-5 lg:col-span-7"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-[#6850DA]" aria-hidden="true" />
            <h2 className="font-display text-base font-bold text-[#20232D]">Match roster</h2>
          </div>
          <span className="text-xs text-[#555B66]">
            Round-level data · No life-state or weapon tracking
          </span>
        </div>

        <p className="mt-1.5 text-xs text-[#555B66]">
          Displays verified player handles and selected agents from official match records. Per-round
          alive status, weapons, health, and positions are not present in this dataset.
        </p>

        <div className="mt-3.5 grid gap-3.5 sm:grid-cols-2">
          {renderTeamRoster(teamA, paletteA)}
          {teamB && teamB.team_id !== teamA?.team_id ? renderTeamRoster(teamB, paletteB) : null}
        </div>
      </section>

      {/* Capabilities, Attribution & Permitted Usage Scope */}
      <section
        aria-label="Dataset capabilities and usage disclosures"
        className="clay-card min-w-0 space-y-3.5 p-4 sm:p-5 lg:col-span-5"
      >
        <div>
          <h2 className="font-display text-base font-bold text-[#20232D]">
            Source scope &amp; governance
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-[#555B66]">
            {mapDetail.source_attribution}
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5">
          <ClayChip tone="positive">
            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
            <span>Clutch notables (1v2+)</span>
          </ClayChip>
          <ClayChip tone="positive">
            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
            <span>Economy loadouts</span>
          </ClayChip>
          <ClayChip tone="warning">
            <AlertTriangle className="h-3 w-3" aria-hidden="true" />
            <span>Advantage reversal unavailable</span>
          </ClayChip>
          <ClayChip tone="neutral">
            <Lock className="h-3 w-3" aria-hidden="true" />
            <span>External AI disabled</span>
          </ClayChip>
        </div>

        <div className="space-y-1.5 rounded-[14px] border border-[#E3E4E0] bg-[#F8F8F6] p-3 text-xs text-[#555B66]">
          <div className="flex items-center gap-1.5 font-semibold text-[#20232D]">
            <ShieldAlert className="h-3.5 w-3.5 text-[#886222]" aria-hidden="true" />
            <span>Terms &amp; non-endorsement notice</span>
          </div>
          <p>
            RoundLens is an independent non-commercial spectator project and is not affiliated with
            or endorsed by Riot Games, VALORANT, or VCT Reference.
          </p>
          <ul className="list-disc space-y-1 pl-4">
            {mapDetail.prohibited_uses.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <p className="break-words pt-1 text-[11px] text-[#737985]">
            Source terms:{" "}
            <a
              href={mapDetail.terms_url}
              target="_blank"
              rel="noreferrer"
              className="break-all underline hover:text-[#20232D]"
            >
              {mapDetail.terms_url}
            </a>
            {summary?.source_classification ? ` · Provenance: ${summary.source_classification}` : ""}
          </p>
        </div>
      </section>
    </div>
  );
}
