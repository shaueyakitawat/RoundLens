"use client";

import { Calendar, ChevronDown, Database, Layers } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import type { RoundReviewMatchSummaryDto } from "@/types/api";

interface ReviewMatchSelectorProps {
  matches: RoundReviewMatchSummaryDto[];
  selectedMatchId: string | null;
  selectedMapId: string | null;
  onSelectMatch: (matchId: string, mapId?: string) => void;
}

function formatUtcDate(raw?: string | null): string | null {
  if (!raw) return null;
  const dt = new Date(raw);
  if (Number.isNaN(dt.getTime())) return null;
  return new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(dt);
}

export function ReviewMatchSelector({
  matches,
  selectedMatchId,
  selectedMapId,
  onSelectMatch,
}: ReviewMatchSelectorProps) {
  const activeSummary =
    matches.find((m) => m.match_id === selectedMatchId) ?? matches[0] ?? null;
  const activeMap =
    activeSummary?.maps.find((mp) => mp.map_id === selectedMapId) ??
    activeSummary?.maps[0] ??
    null;
  const formattedDate = formatUtcDate(activeSummary?.match_date);

  return (
    <div className="flex min-w-0 flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
      <div className="flex min-w-0 w-full flex-wrap items-center gap-2.5 sm:w-auto">
        {matches.length > 0 ? (
          <label className="relative flex min-w-0 w-full flex-col items-start gap-1.5 sm:w-auto sm:flex-row sm:items-center sm:gap-2">
            <span className="shrink-0 text-xs font-semibold text-[#555B66]">
              Select pro match
            </span>
            <div className="relative flex min-w-0 w-full max-w-full items-center sm:w-auto">
              <Layers
                aria-hidden="true"
                className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-[#6850DA]"
              />
              <select
                aria-label="Select pro match"
                value={selectedMatchId ?? ""}
                onChange={(e) => onSelectMatch(e.target.value)}
                className="min-h-9 w-full max-w-full truncate appearance-none rounded-full border border-[#D9DBD5] bg-white pl-8 pr-8 text-xs font-semibold text-[#20232D] shadow-xs hover:border-[#B9BCC4] sm:w-auto sm:max-w-[420px]"
              >
                {matches.map((m) => {
                  const mp = m.maps[0];
                  const teamLabel = m.teams.map((t) => t.name).join(" vs ");
                  const upsetMeta =
                    typeof m.upset_round_count === "number" && m.upset_round_count > 0
                      ? ` · ${m.upset_round_count} upsets`
                      : "";
                  const mapMeta = mp ? `${mp.map_name} · ${mp.round_count}r${upsetMeta}` : "";
                  return (
                    <option key={m.match_id} value={m.match_id}>
                      {teamLabel} — {mapMeta} ({m.tournament_name ?? "VCT"})
                    </option>
                  );
                })}
              </select>
              <ChevronDown
                aria-hidden="true"
                className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-[#555B66]"
              />
            </div>
          </label>
        ) : null}

        {activeSummary?.tournament_name ? (
          <span className="text-xs font-medium text-[#555B66]">
            {activeSummary.tournament_name}
          </span>
        ) : null}

        {formattedDate ? (
          <span className="inline-flex items-center gap-1 text-xs text-[#555B66]">
            <Calendar className="h-3.5 w-3.5 text-[#737985]" aria-hidden="true" />
            <span>{formattedDate}</span>
          </span>
        ) : null}

        {activeMap ? (
          <span className="text-xs text-[#555B66]">
            {activeMap.map_name} · {activeMap.round_count} completed rounds
          </span>
        ) : null}
      </div>

      <ClayChip tone="brand" className="max-w-full self-start text-[11px] sm:self-auto">
        <Database className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span className="min-w-0 break-words">PRO MATCH REVIEW · COMPLETED ROUNDS (NO REPLAY)</span>
      </ClayChip>
    </div>
  );
}
