"use client";

import { AlertTriangle, Loader2, PlayCircle, RefreshCw } from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { ReviewCapabilities } from "@/components/review/ReviewCapabilities";
import { ReviewEvidenceDrawer } from "@/components/review/ReviewEvidenceDrawer";
import { ReviewInsightCard } from "@/components/review/ReviewInsightCard";
import { ReviewMatchSelector } from "@/components/review/ReviewMatchSelector";
import { ReviewRoundNavigator } from "@/components/review/ReviewRoundNavigator";
import { ReviewScoreboard } from "@/components/review/ReviewScoreboard";
import { ClayButton } from "@/components/ui/ClayButton";
import type { UseRoundReviewResult } from "@/hooks/useRoundReview";

interface ProfessionalMatchReviewProps {
  review: UseRoundReviewResult;
  onSwitchToReplay: () => void;
}

export function ProfessionalMatchReview({
  review,
  onSwitchToReplay,
}: ProfessionalMatchReviewProps) {
  if (review.status === "loading" && !review.mapDetail) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="clay-card flex flex-col items-center justify-center px-4 py-14 text-center"
      >
        <Loader2 className="mb-3 h-6 w-6 animate-spin text-[#6850DA]" aria-hidden="true" />
        <p className="font-display text-base font-bold text-[#20232D]">
          {review.isConnectingSlow
            ? "Connecting to the analysis engine…"
            : "Loading completed professional match reviews…"}
        </p>
        <p className="mt-1.5 max-w-md text-xs text-[#555B66]">
          {review.isConnectingSlow
            ? "Initial connection may take a few seconds while preparing match data and insight checks."
            : "Fetching VCT Reference round-level data and deterministic insight analysis."}
        </p>
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
          <ClayButton variant="secondary" size="sm" onClick={review.retry}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </ClayButton>
          <ClayButton variant="ghost" size="sm" onClick={onSwitchToReplay}>
            <span>Interactive replay</span>
          </ClayButton>
        </div>
      </div>
    );
  }

  if (review.status === "error" && review.error && !review.mapDetail) {
    return (
      <div className="space-y-3">
        <StatusBanner error={review.error} onRetry={review.retry} />
        <div className="clay-card flex flex-wrap items-center justify-between gap-3 p-4 text-sm text-[#555B66]">
          <span>
            Professional match reviews are temporarily unavailable. You can switch to the verified
            synthetic interactive replay demonstration instead.
          </span>
          <ClayButton variant="primary" size="sm" onClick={onSwitchToReplay}>
            <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Switch to Interactive replay</span>
          </ClayButton>
        </div>
      </div>
    );
  }

  if (review.status === "empty" || !review.mapDetail || !review.selectedRound) {
    return (
      <div className="clay-card flex flex-col items-start justify-between gap-3 p-5 sm:flex-row sm:items-center">
        <div className="flex items-start gap-2.5 text-sm text-[#555B66]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#886222]" aria-hidden="true" />
          <div>
            <div className="font-display font-bold text-[#20232D]">
              No permitted professional reviews available
            </div>
            <p className="mt-0.5 text-xs">
              No public completed-round review catalogue was returned. Synthetic interactive replay
              remains available.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <ClayButton variant="secondary" size="sm" onClick={review.retry}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </ClayButton>
          <ClayButton variant="primary" size="sm" onClick={onSwitchToReplay}>
            <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Switch to Interactive replay</span>
          </ClayButton>
        </div>
      </div>
    );
  }

  const activeSummary =
    review.matches.find((m) => m.match_id === review.selectedMatchId) ?? review.matches[0] ?? null;

  return (
    <div className="min-w-0 space-y-3.5 sm:space-y-4">
      {review.error ? <StatusBanner error={review.error} onRetry={review.retry} compact /> : null}

      <ReviewMatchSelector
        matches={review.matches}
        selectedMatchId={review.selectedMatchId}
        selectedMapId={review.selectedMapId}
        onSelectMatch={(mid, gid) => review.selectMatch(mid, gid)}
      />

      <ReviewScoreboard mapDetail={review.mapDetail} round={review.selectedRound} />

      <ReviewRoundNavigator
        rounds={review.mapDetail.rounds}
        visibleRounds={review.visibleRounds}
        selectedRoundNumber={review.selectedRoundNumber}
        roundFilter={review.roundFilter}
        onSelectRound={review.selectRound}
        onPreviousRound={review.previousRound}
        onNextRound={review.nextRound}
        onSetRoundFilter={review.setRoundFilter}
      />

      <ReviewInsightCard
        mapDetail={review.mapDetail}
        round={review.selectedRound}
        onOpenEvidence={() => review.setEvidenceOpen(true)}
      />

      <ReviewCapabilities mapDetail={review.mapDetail} summary={activeSummary} />

      <ReviewEvidenceDrawer
        isOpen={review.isEvidenceOpen}
        mapDetail={review.mapDetail}
        round={review.selectedRound}
        onClose={() => review.setEvidenceOpen(false)}
      />
    </div>
  );
}
