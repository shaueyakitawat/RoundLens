"use client";

import { ChevronLeft, ChevronRight, Sparkles } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import {
  isQualifyingKeyReviewRound,
  matchesReviewFilter,
  type RoundReviewFilter,
} from "@/hooks/useRoundReview";
import type { RoundReviewRoundDto } from "@/types/api";

interface ReviewRoundNavigatorProps {
  rounds: RoundReviewRoundDto[];
  visibleRounds: RoundReviewRoundDto[];
  selectedRoundNumber: number;
  roundFilter: RoundReviewFilter;
  onSelectRound: (roundNumber: number) => void;
  onPreviousRound: () => void;
  onNextRound: () => void;
  onSetRoundFilter: (filter: RoundReviewFilter) => void;
}

const SHORT_TRIGGER_TAG: Record<string, string> = {
  CLUTCH: "Clutch",
  ECONOMY_UPSET: "Eco",
  ADVANTAGE_REVERSAL: "Rev",
};

export function ReviewRoundNavigator({
  rounds,
  visibleRounds,
  selectedRoundNumber,
  roundFilter,
  onSelectRound,
  onPreviousRound,
  onNextRound,
  onSetRoundFilter,
}: ReviewRoundNavigatorProps) {
  const keyCount = rounds.filter(isQualifyingKeyReviewRound).length;
  const combinedCount = rounds.filter((r) => matchesReviewFilter(r, "combined")).length;
  const clutchCount = rounds.filter((r) => matchesReviewFilter(r, "clutch")).length;
  const economyCount = rounds.filter((r) => matchesReviewFilter(r, "economy")).length;
  const activeIdx = visibleRounds.findIndex((r) => r.round_number === selectedRoundNumber);
  const hasPrev = activeIdx > 0;
  const hasNext = activeIdx >= 0 && activeIdx < visibleRounds.length - 1;

  return (
    <section
      aria-label="Completed-round selector and filter"
      className="clay-card px-4 py-3 sm:px-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <ClayButton
            variant="secondary"
            size="sm"
            onClick={onPreviousRound}
            disabled={!hasPrev}
            aria-label="Previous round"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Previous round</span>
          </ClayButton>

          <ClayButton
            variant="secondary"
            size="sm"
            onClick={onNextRound}
            disabled={!hasNext}
            aria-label="Next round"
          >
            <span>Next round</span>
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </ClayButton>
        </div>

        <div
          role="group"
          aria-label="Filter professional rounds"
          className="flex flex-wrap items-center gap-1.5"
        >
          <button
            type="button"
            aria-pressed={roundFilter === "all"}
            onClick={() => onSetRoundFilter("all")}
            className={`min-h-8 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
              roundFilter === "all"
                ? "clay-primary text-white"
                : "border border-[#D9DBD5] bg-white text-[#555B66] hover:text-[#20232D]"
            }`}
          >
            All rounds ({rounds.length})
          </button>

          <button
            type="button"
            aria-pressed={roundFilter === "key"}
            onClick={() => onSetRoundFilter("key")}
            className={`inline-flex min-h-8 items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
              roundFilter === "key"
                ? "clay-primary text-white"
                : "border border-[#D9DBD5] bg-white text-[#555B66] hover:text-[#20232D]"
            }`}
          >
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            <span>Key rounds ({keyCount})</span>
          </button>

          {combinedCount > 0 ? (
            <button
              type="button"
              aria-pressed={roundFilter === "combined"}
              onClick={() => onSetRoundFilter("combined")}
              className={`min-h-8 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                roundFilter === "combined"
                  ? "clay-primary text-white"
                  : "border border-[#D9DBD5] bg-white text-[#555B66] hover:text-[#20232D]"
              }`}
            >
              Combined ({combinedCount})
            </button>
          ) : null}

          {clutchCount > 0 ? (
            <button
              type="button"
              aria-pressed={roundFilter === "clutch"}
              onClick={() => onSetRoundFilter("clutch")}
              className={`min-h-8 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                roundFilter === "clutch"
                  ? "clay-primary text-white"
                  : "border border-[#D9DBD5] bg-white text-[#555B66] hover:text-[#20232D]"
              }`}
            >
              Clutches ({clutchCount})
            </button>
          ) : null}

          {economyCount > 0 ? (
            <button
              type="button"
              aria-pressed={roundFilter === "economy"}
              onClick={() => onSetRoundFilter("economy")}
              className={`min-h-8 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                roundFilter === "economy"
                  ? "clay-primary text-white"
                  : "border border-[#D9DBD5] bg-white text-[#555B66] hover:text-[#20232D]"
              }`}
            >
              Economy upsets ({economyCount})
            </button>
          ) : null}
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        {visibleRounds.map((r) => {
          const isSelected = r.round_number === selectedRoundNumber;
          const isKey = isQualifyingKeyReviewRound(r);
          const triggerBadge = r.primary_trigger
            ? (SHORT_TRIGGER_TAG[r.primary_trigger] ?? r.primary_trigger)
            : null;
          const multiTrigger = isKey && r.additional_triggers.length > 0;
          return (
            <button
              key={r.round_id}
              type="button"
              aria-current={isSelected ? "true" : undefined}
              onClick={() => onSelectRound(r.round_number)}
              className={`inline-flex h-8 min-w-9 items-center justify-center gap-1 rounded-full px-2.5 text-xs font-semibold tabular-nums transition-all cursor-pointer ${
                isSelected
                  ? "clay-primary text-white"
                  : isKey
                    ? "border border-[#D3CBFB] bg-[#F4F1FF] text-[#4C35B8] hover:border-[#6850DA]"
                    : "border border-[#DDDFDA] bg-[#F6F6F3] text-[#555B66] hover:border-[#B9BCC4] hover:text-[#20232D]"
              }`}
              title={
                isKey && triggerBadge
                  ? `Round ${r.round_number}: ${triggerBadge}${multiTrigger ? " + combined" : ""}`
                  : `Round ${r.round_number}: No qualifying clutch or economy upset`
              }
            >
              <span>R{r.round_number}</span>
              {isKey && triggerBadge ? (
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold leading-none ${
                    isSelected
                      ? "bg-white/20 text-white"
                      : "bg-[#6850DA]/12 text-[#4C35B8]"
                  }`}
                >
                  {triggerBadge}
                  {multiTrigger ? "+" : ""}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>
    </section>
  );
}
