"use client";

import { Eye, Info, Layers } from "lucide-react";
import type { MatchSummaryDto } from "@/types/api";

interface SpectatorHeaderProps {
  sourceLabel: string;
  matches: MatchSummaryDto[];
  selectedMatchId: string | null;
  onSelectMatch: (matchId: string) => void;
  onOpenEvaluation: () => void;
}

export function SpectatorHeader({
  sourceLabel,
  matches,
  selectedMatchId,
  onSelectMatch,
  onOpenEvaluation,
}: SpectatorHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-[#262D3B] bg-[#0B0D12]/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#FF4655] text-white shadow-sm">
            <Eye className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-base font-semibold tracking-tight text-[#F3F4F6]">
                RoundLens
              </span>
              <span className="hidden text-xs text-[#9CA3AF] sm:inline">
                See the play behind the play.
              </span>
            </div>
            <p className="text-[11px] font-medium tracking-wide text-amber-300/90">
              {sourceLabel}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          {matches.length > 0 && (
            <label className="flex items-center gap-2 text-xs text-[#9CA3AF]">
              <Layers className="h-3.5 w-3.5 text-[#9CA3AF]" aria-hidden="true" />
              <span className="sr-only">Select synthetic dataset</span>
              <select
                aria-label="Select synthetic dataset"
                value={selectedMatchId ?? ""}
                onChange={(e) => onSelectMatch(e.target.value)}
                className="max-w-[230px] rounded-md border border-[#262D3B] bg-[#141820] px-2.5 py-1.5 text-xs font-medium text-[#F3F4F6] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655] sm:max-w-[300px]"
              >
                {matches.map((m) => (
                  <option key={m.match_id} value={m.match_id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
            </label>
          )}

          <button
            type="button"
            onClick={onOpenEvaluation}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#141820] px-2.5 py-1.5 text-xs font-medium text-[#D1D5DB] transition-colors hover:border-[#374151] hover:bg-[#1B202A] hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
          >
            <Info className="h-3.5 w-3.5 text-[#9CA3AF]" aria-hidden="true" />
            <span>Methodology &amp; Status</span>
          </button>
        </div>
      </div>
    </header>
  );
}
