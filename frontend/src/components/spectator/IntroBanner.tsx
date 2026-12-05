"use client";

import { Compass, Play, X } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayIconButton } from "@/components/ui/ClayIconButton";

interface IntroBannerProps {
  onStartReplay: () => void;
  onExploreRounds: () => void;
  onDismiss: () => void;
}

export function IntroBanner({
  onStartReplay,
  onExploreRounds,
  onDismiss,
}: IntroBannerProps) {
  return (
    <section
      aria-label="RoundLens spectator introduction"
      className="clay-enter rounded-[20px] border border-[#E3E4E0] bg-white px-5 py-4 shadow-[0_2px_10px_-4px_rgba(32,35,45,0.08)] sm:px-6 sm:py-5"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between lg:w-full lg:pr-4">
          <div className="min-w-0">
            <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#20232D] sm:text-[28px]">
              See the play behind the play.
            </h1>
            <p className="mt-1 max-w-2xl text-sm leading-relaxed text-[#555B66]">
              Understand the moments that change a round, before the next one begins.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <ClayButton variant="primary" size="md" onClick={onStartReplay}>
              <Play className="h-4 w-4 fill-current" aria-hidden="true" />
              <span>Start replay</span>
            </ClayButton>
            <ClayButton variant="secondary" size="md" onClick={onExploreRounds}>
              <Compass className="h-4 w-4 text-[#6850DA]" aria-hidden="true" />
              <span>Explore key rounds</span>
            </ClayButton>
          </div>
        </div>

        <ClayIconButton
          size="sm"
          aria-label="Dismiss introduction"
          onClick={onDismiss}
          className="shrink-0"
        >
          <X className="h-4 w-4 text-[#555B66]" />
        </ClayIconButton>
      </div>
    </section>
  );
}
