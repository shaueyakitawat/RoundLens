"use client";

import { Compass, Play, Sparkles, X } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayIconButton } from "@/components/ui/ClayIconButton";

interface IntroBannerProps {
  mode?: "professional" | "replay";
  featuredLabel?: string | null;
  onStartReplay: () => void;
  onExperienceAiReplay?: () => void;
  onExploreRounds: () => void;
  onDismiss: () => void;
}

const THREE_STEPS = [
  { num: "1", title: "Watch the round", detail: "Track verified round outcomes or live-paced telemetry." },
  {
    num: "2",
    title: "Understand the unexpected outcome",
    detail: "Spot why a clutch, comeback, or eco buy flipped the round.",
  },
  {
    num: "3",
    title: "Inspect the evidence",
    detail: "Audit every claim against source records and honest limits.",
  },
];

export function IntroBanner({
  mode = "replay",
  featuredLabel,
  onStartReplay,
  onExperienceAiReplay,
  onExploreRounds,
  onDismiss,
}: IntroBannerProps) {
  const showAiCta = mode === "professional" && Boolean(onExperienceAiReplay);

  return (
    <section
      aria-label="RoundLens spectator introduction"
      className="clay-enter rounded-[20px] border border-[#E3E4E0] bg-white px-5 py-4 shadow-[0_2px_10px_-4px_rgba(32,35,45,0.08)] sm:px-6 sm:py-5"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1 space-y-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-[#6850DA]">
                <span>RoundLens Spectator Brief</span>
                {featuredLabel ? (
                  <span className="rounded-full bg-[#ECE8FF] px-2.5 py-0.5 text-[11px] font-semibold text-[#4C35B8]">
                    Featured: {featuredLabel}
                  </span>
                ) : null}
              </div>
              <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-[#20232D] sm:text-[26px]">
                See the play behind the play.
              </h1>
              <p className="mt-0.5 max-w-2xl text-sm leading-relaxed text-[#555B66]">
                Understand why unexpected VALORANT rounds turned — without rewinding VODs or leaving
                the match.
              </p>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2.5">
              {showAiCta ? (
                <ClayButton variant="primary" size="md" onClick={onExperienceAiReplay}>
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  <span>Experience the AI-powered replay</span>
                </ClayButton>
              ) : (
                <ClayButton variant="primary" size="md" onClick={onStartReplay}>
                  <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                  <span>Start replay</span>
                </ClayButton>
              )}
              <ClayButton variant="secondary" size="md" onClick={onExploreRounds}>
                <Compass className="h-4 w-4 text-[#6850DA]" aria-hidden="true" />
                <span>Explore key rounds</span>
              </ClayButton>
            </div>
          </div>

          <ol className="grid gap-2 border-t border-[#ECECE8] pt-3 sm:grid-cols-3">
            {THREE_STEPS.map((step) => (
              <li
                key={step.num}
                className="flex items-start gap-2 rounded-[12px] bg-[#F8F8F6] px-3 py-2 text-xs"
              >
                <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#ECE8FF] font-mono text-[11px] font-bold text-[#4C35B8]">
                  {step.num}
                </span>
                <div className="min-w-0">
                  <div className="font-semibold text-[#20232D]">{step.title}</div>
                  <div className="text-[#555B66]">{step.detail}</div>
                </div>
              </li>
            ))}
          </ol>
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
