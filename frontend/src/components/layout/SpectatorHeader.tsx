"use client";

import { ChevronDown, Info, Layers } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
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
    <header className="clay-enter pt-4 sm:pt-5">
      <div className="mx-auto max-w-[1380px] px-4 sm:px-6 lg:px-8">
        <ClayCard
          variant="surface"
          padding="sm"
          className="flex flex-col gap-3 rounded-[24px] px-4 py-3.5 sm:px-5 lg:flex-row lg:items-center lg:justify-between"
        >
          {/* Left: Brand Lockup & Synthetic Disclosure */}
          <div className="flex flex-wrap items-center gap-3 sm:gap-4">
            <div className="flex items-center gap-3">
              {/* Custom Clay Arena Lens Emblem */}
              <div
                aria-hidden="true"
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-[15px] bg-gradient-to-br from-[#8D6DF7] via-[#7856E8] to-[#5D3CC7] shadow-[0_10px_18px_-8px_rgba(93,60,199,0.55),inset_0_2px_3px_rgba(255,255,255,0.45),inset_0_-3px_5px_rgba(45,20,122,0.35)]"
              >
                <svg
                  width="24"
                  height="24"
                  viewBox="0 0 24 24"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <circle
                    cx="12"
                    cy="12"
                    r="8"
                    stroke="rgba(255,255,255,0.92)"
                    strokeWidth="2"
                  />
                  <path
                    d="M6.8 14.2C8.4 10.6 11.4 9.2 15.8 9.2"
                    stroke="#B8EBD8"
                    strokeWidth="2.1"
                    strokeLinecap="round"
                  />
                  <circle cx="15.8" cy="9.2" r="2.2" fill="#FFFFFF" />
                </svg>
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-display text-base font-extrabold tracking-tight text-[#24233B] sm:text-lg">
                    RoundLens
                  </span>
                  <span className="hidden text-xs font-medium text-[#615D78] sm:inline">
                    See the play behind the play
                  </span>
                </div>
                <div className="mt-1">
                  <ClayChip
                    tone="warning"
                    className="max-w-full whitespace-normal text-left text-[10px] font-bold uppercase leading-snug tracking-wider"
                  >
                    {sourceLabel}
                  </ClayChip>
                </div>
              </div>
            </div>
          </div>

          {/* Right: Dataset Selector & Methodology Action */}
          <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center lg:justify-end">
            {matches.length > 0 ? (
              <label className="relative flex min-w-0 flex-1 items-center sm:flex-initial">
                <Layers
                  aria-hidden="true"
                  className="pointer-events-none absolute left-3.5 h-4 w-4 text-[#7856E8]"
                />
                <span className="sr-only">Select synthetic dataset</span>
                <select
                  aria-label="Select synthetic dataset"
                  value={selectedMatchId ?? ""}
                  onChange={(e) => onSelectMatch(e.target.value)}
                  className="min-h-11 w-full appearance-none rounded-full border border-white/80 bg-[#E3DEEF] pl-10 pr-9 text-xs font-semibold text-[#24233B] shadow-[inset_0_2px_6px_rgba(95,86,138,0.22),inset_0_-1px_3px_rgba(255,255,255,0.75)] transition-colors hover:bg-[#DDD7EC] sm:w-auto sm:max-w-[385px]"
                >
                  {matches.map((m) => (
                    <option key={m.match_id} value={m.match_id}>
                      {m.display_name}
                    </option>
                  ))}
                </select>
                <ChevronDown
                  aria-hidden="true"
                  className="pointer-events-none absolute right-3.5 h-4 w-4 text-[#615D78]"
                />
              </label>
            ) : null}

            <ClayButton
              variant="secondary"
              size="md"
              onClick={onOpenEvaluation}
              className="w-full sm:w-auto"
            >
              <Info className="h-4 w-4 text-[#7856E8]" aria-hidden="true" />
              <span>Methodology &amp; Status</span>
            </ClayButton>
          </div>
        </ClayCard>
      </div>
    </header>
  );
}
