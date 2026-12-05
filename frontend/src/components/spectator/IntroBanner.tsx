"use client";

import { ArrowUpRight, Play, Sparkles, X } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayIconButton } from "@/components/ui/ClayIconButton";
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
  const featuredJumps = demoConfig.showcase_scenarios.slice(0, 3);

  return (
    <section aria-label="RoundLens spectator introduction" className="clay-enter mb-5">
      <ClayCard variant="insight" padding="lg" className="relative overflow-hidden">
        <div className="flex min-w-0 items-start justify-between gap-3">
          <div className="grid min-w-0 w-full gap-5 lg:grid-cols-[minmax(0,1.45fr)_minmax(240px,0.75fr)] lg:items-center">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <ClayChip tone="brand">
                  <Sparkles className="h-3 w-3 text-[#7856E8]" aria-hidden="true" />
                  <span>Second-Screen Companion</span>
                </ClayChip>
                <ClayChip tone="warning">{demoConfig.source_label}</ClayChip>
              </div>

              <h1 className="mt-3 font-display text-[28px] font-extrabold leading-[1.12] tracking-tight text-[#24233B] sm:text-[36px] lg:text-[40px]">
                Understand the round you just watched.
              </h1>

              <p className="mt-2.5 max-w-2xl text-sm leading-relaxed text-[#615D78] sm:text-[15px]">
                RoundLens stays quiet during live action and routine rounds, then surfaces a
                concise, evidence-backed explanation during the between-round buy phase when an
                unexpected swing, clutch, or economy upset occurs.
              </p>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <ClayButton variant="primary" size="lg" onClick={onStartReplay}>
                  <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                  <span>Start Replay</span>
                </ClayButton>
                <span className="text-xs font-medium text-[#6C6684]">
                  Press{" "}
                  <kbd className="rounded-md bg-white px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#24233B] shadow-xs">
                    Space
                  </kbd>{" "}
                  anytime to play or pause
                </span>
              </div>
            </div>

            {/* Subtle Geometric Clay Turning-Point Illustration */}
            <div aria-hidden="true" className="hidden lg:flex lg:justify-center">
              <div className="clay-elevated flex w-full max-w-[300px] flex-col gap-2.5 rounded-[22px] p-4">
                <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-[#6C6684]">
                  <span>Buy-Phase Lens</span>
                  <span className="rounded-full bg-[#DAE5FF] px-2 py-0.5 text-[#244AA8]">
                    Grounded
                  </span>
                </div>
                <svg
                  viewBox="0 0 240 84"
                  className="h-20 w-full"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <rect
                    x="2"
                    y="2"
                    width="236"
                    height="80"
                    rx="14"
                    fill="#F2EFFC"
                    stroke="rgba(120,86,232,0.14)"
                  />
                  <line
                    x1="18"
                    y1="56"
                    x2="222"
                    y2="56"
                    stroke="#DCD5F2"
                    strokeWidth="2"
                    strokeDasharray="4 4"
                  />
                  <path
                    d="M20 56 C56 56, 78 62, 108 54 C138 46, 152 24, 186 22 C204 21, 214 20, 222 20"
                    stroke="#7856E8"
                    strokeWidth="3.5"
                    strokeLinecap="round"
                  />
                  <circle cx="108" cy="54" r="6" fill="#E96B87" stroke="#FFFFFF" strokeWidth="2.5" />
                  <circle cx="152" cy="30" r="7" fill="#7856E8" stroke="#FFFFFF" strokeWidth="2.5" />
                  <circle cx="212" cy="20" r="6" fill="#258267" stroke="#FFFFFF" strokeWidth="2.5" />
                </svg>
                <div className="flex items-center justify-between text-[11px] font-medium text-[#615D78]">
                  <span>Deficit</span>
                  <span className="font-semibold text-[#5335B8]">Swing Verified</span>
                  <span className="font-semibold text-[#175F4A]">Outcome</span>
                </div>
              </div>
            </div>
          </div>

          <ClayIconButton
            size="sm"
            aria-label="Dismiss introduction"
            onClick={onDismiss}
            className="shrink-0"
          >
            <X className="h-4 w-4 text-[#615D78]" />
          </ClayIconButton>
        </div>

        {featuredJumps.length > 0 ? (
          <div className="mt-5 border-t border-[#DED8F0]/80 pt-4">
            <div className="mb-2.5 text-[11px] font-bold uppercase tracking-wider text-[#6C6684]">
              Curated completed-round jumps
            </div>
            <div className="grid min-w-0 grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {featuredJumps.map((item) => (
                <button
                  key={item.showcase_id}
                  type="button"
                  onClick={() => onJumpShowcase(item)}
                  className="clay-button group flex min-h-11 min-w-0 items-center justify-between gap-2.5 rounded-[18px] px-3.5 py-2.5 text-left"
                >
                  <div className="min-w-0">
                    <div className="truncate text-xs font-bold text-[#24233B]">
                      {item.title}
                    </div>
                    <div className="truncate text-[11px] capitalize text-[#615D78]">
                      {item.category_label.toLowerCase().replaceAll("_", " ")}
                    </div>
                  </div>
                  <ArrowUpRight
                    aria-hidden="true"
                    className="h-4 w-4 shrink-0 text-[#7856E8] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                  />
                </button>
              ))}
            </div>
          </div>
        ) : null}
      </ClayCard>
    </section>
  );
}
