"use client";

import { Play, Sparkles, X } from "lucide-react";
import type { DemoConfigDto, DemoShowcaseItemDto } from "@/types/api";

interface IntroBannerProps {
  demoConfig: DemoConfigDto;
  onStartReplay: () => void;
  onJumpShowcase: (item: DemoShowcaseItemDto) => void;
  onDismiss: () => void;
}

export function IntroBanner({
  demoConfig,
  onStartReplay,
  onJumpShowcase,
  onDismiss,
}: IntroBannerProps) {
  const quickJumps = demoConfig.showcase_scenarios.slice(0, 3);

  return (
    <section
      aria-label="RoundLens spectator introduction"
      className="rounded-xl border border-[#262D3B] bg-[#141820] p-4 sm:p-5"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded bg-[#FF4655]/15 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-[#FF4655]">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Second-Screen Companion
            </span>
            <span className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-200">
              {demoConfig.source_label}
            </span>
          </div>
          <h1 className="text-lg font-semibold tracking-tight text-[#F3F4F6] sm:text-xl">
            Understand the round you just watched.
          </h1>
          <p className="max-w-3xl text-sm leading-relaxed text-[#9CA3AF]">
            RoundLens stays quiet during live action and normal rounds, then surfaces a
            concise, evidence-backed explanation during the between-round buy phase
            when an unexpected swing, clutch, or economy upset occurs.
          </p>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss introduction"
          className="rounded-md p-1.5 text-[#9CA3AF] hover:bg-[#1B202A] hover:text-[#F3F4F6] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={onStartReplay}
          className="inline-flex items-center gap-2 rounded-md bg-[#FF4655] px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#E03B49] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
        >
          <Play className="h-4 w-4 fill-current" aria-hidden="true" />
          Start Replay
        </button>

        {quickJumps.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-[#9CA3AF]">
              Curated completed-round jumps:
            </span>
            {quickJumps.map((item) => (
              <button
                key={item.showcase_id}
                type="button"
                onClick={() => onJumpShowcase(item)}
                className="rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-1.5 text-xs font-medium text-[#E5E7EB] transition-colors hover:border-[#FF4655]/50 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
              >
                {item.title}
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
