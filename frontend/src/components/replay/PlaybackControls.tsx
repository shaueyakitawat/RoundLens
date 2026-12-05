"use client";

import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  Sparkles,
} from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { partitionShowcaseItems } from "@/lib/formatting/presentation";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type {
  DemoConfigDto,
  DemoShowcaseItemDto,
  RoundNavigationResponse,
} from "@/types/api";

interface PlaybackControlsProps {
  demoConfig: DemoConfigDto | null;
  navigation: RoundNavigationResponse | null;
  state: ReplayMachineState;
  onStartReplay: () => void;
  onPause: () => void;
  onResume: () => void;
  onRestartRound: () => void;
  onRestartReplay: () => void;
  onPreviousRound: () => void;
  onNextRound: () => void;
  onSelectRound: (roundNumber: number) => void;
  onSetSpeed: (speed: number) => void;
  onSeekCursor: (cursor: number) => void;
  onJumpShowcase: (item: DemoShowcaseItemDto) => void;
}

export function PlaybackControls({
  demoConfig,
  navigation,
  state,
  onStartReplay,
  onPause,
  onResume,
  onRestartRound,
  onRestartReplay,
  onPreviousRound,
  onNextRound,
  onSelectRound,
  onSetSpeed,
  onSeekCursor,
  onJumpShowcase,
}: PlaybackControlsProps) {
  const speeds = demoConfig?.playback_speeds ?? [1, 2, 4, 8];
  const rounds = navigation?.rounds ?? [];
  const currentRoundIdx = rounds.findIndex((r) => r.round_number === state.roundNumber);
  const hasPrev = currentRoundIdx > 0;
  const hasNext = currentRoundIdx >= 0 && currentRoundIdx < rounds.length - 1;

  const isPlayable = state.lifecycle === "READY" || state.lifecycle === "MATCH_COMPLETE";
  const canPauseResume =
    state.lifecycle === "ROUND_ACTIVE" || state.lifecycle === "BUY_PHASE";

  const { exhibitionJumps, standaloneScenarios } = partitionShowcaseItems(
    demoConfig?.showcase_scenarios ?? [],
    demoConfig?.default_match_id
  );

  return (
    <section aria-label="Replay controls and round navigation">
      <ClayCard variant="surface" padding="md" className="min-w-0 space-y-4">
        {/* Primary Transport Bar & Speed Segmented Switcher */}
        <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            {isPlayable ? (
              <ClayButton variant="primary" size="md" onClick={onStartReplay}>
                <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                <span>{state.lifecycle === "MATCH_COMPLETE" ? "Replay Match" : "Play"}</span>
              </ClayButton>
            ) : canPauseResume ? (
              state.isPaused ? (
                <ClayButton variant="primary" size="md" onClick={onResume}>
                  <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                  <span>Resume</span>
                </ClayButton>
              ) : (
                <ClayButton variant="secondary" size="md" onClick={onPause}>
                  <Pause className="h-4 w-4" aria-hidden="true" />
                  <span>Pause</span>
                </ClayButton>
              )
            ) : null}

            <ClayButton
              variant="secondary"
              size="md"
              aria-label="Restart current round"
              onClick={onRestartRound}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Restart Round</span>
            </ClayButton>

            <ClayButton
              variant="secondary"
              size="md"
              aria-label="Restart full replay"
              onClick={onRestartReplay}
            >
              <span>Restart Match</span>
            </ClayButton>

            <ClayButton
              variant="secondary"
              size="md"
              disabled={!hasPrev}
              aria-label="Previous round"
              onClick={onPreviousRound}
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Prev</span>
            </ClayButton>

            {state.lifecycle === "BUY_PHASE" && hasNext ? (
              <ClayButton
                variant="soft"
                size="md"
                aria-label="Skip buy phase"
                onClick={onNextRound}
              >
                <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Skip Buy Phase</span>
              </ClayButton>
            ) : (
              <ClayButton
                variant="secondary"
                size="md"
                disabled={!hasNext}
                aria-label="Next round"
                onClick={onNextRound}
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </ClayButton>
            )}
          </div>

          {/* Recessed Speed Switcher */}
          <div className="flex flex-wrap items-center gap-2.5 self-start xl:self-auto">
            <span className="text-xs font-bold uppercase tracking-wider text-[#6C6684]">
              Speed
            </span>
            <div
              role="group"
              aria-label="Playback speed"
              className="inline-flex items-center gap-1 rounded-full border border-white/75 bg-[#E3DEEF] p-1 shadow-[inset_0_2px_5px_rgba(95,86,138,0.22)]"
            >
              {speeds.map((spd) => {
                const active = state.speed === spd;
                return (
                  <button
                    key={spd}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onSetSpeed(spd)}
                    className={`min-h-9 min-w-[2.5rem] rounded-full px-2.5 text-xs font-bold transition-all cursor-pointer sm:min-w-[2.6rem] sm:px-3 ${
                      active
                        ? "clay-primary text-white shadow-sm"
                        : "text-[#615D78] hover:text-[#24233B]"
                    }`}
                  >
                    {spd}x
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Event Cursor Scrubber */}
        <div className="rounded-[18px] bg-[#F2EFFB] px-4 py-3 shadow-[inset_0_1.5px_3px_rgba(255,255,255,0.85)]">
          <div className="mb-2 flex items-center justify-between gap-2 text-xs">
            <label htmlFor="event-cursor-seek" className="font-bold text-[#24233B]">
              Event Timeline Position
            </label>
            <span className="font-mono font-bold text-[#5335B8] tabular-nums">
              {state.displayedCursor} / {state.totalCompetitiveEvents}
            </span>
          </div>
          <input
            id="event-cursor-seek"
            type="range"
            min={0}
            max={Math.max(0, state.totalCompetitiveEvents)}
            value={state.displayedCursor}
            disabled={state.totalCompetitiveEvents === 0}
            onChange={(e) => onSeekCursor(Number(e.target.value))}
            className="clay-range"
          />
        </div>

        {/* Round Selector Strip */}
        {rounds.length > 0 ? (
          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
            <div className="text-xs font-bold uppercase tracking-wider text-[#6C6684]">
              Match Rounds (No Future Spoilers)
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {rounds.map((r) => {
                const current = state.roundNumber === r.round_number;
                return (
                  <button
                    key={r.round_number}
                    type="button"
                    onClick={() => onSelectRound(r.round_number)}
                    className={`min-h-10 min-w-[2.6rem] rounded-full px-3 text-xs font-extrabold transition-all cursor-pointer ${
                      current
                        ? "clay-primary text-white"
                        : "clay-button text-[#4C4766] hover:text-[#24233B]"
                    }`}
                  >
                    R{r.round_number}
                  </button>
                );
              })}
            </div>
          </div>
        ) : null}

        {/* Cleanly Partitioned Curated Exhibition Jumps + Standalone Validation Scenarios */}
        {exhibitionJumps.length > 0 || standaloneScenarios.length > 0 ? (
          <div className="space-y-4 border-t border-[#E4DFF2] pt-3.5">
            {exhibitionJumps.length > 0 ? (
              <div>
                <div className="mb-2.5 flex flex-wrap items-center gap-2 text-xs font-bold text-[#24233B]">
                  <Sparkles className="h-3.5 w-3.5 text-[#7856E8]" aria-hidden="true" />
                  <span>Curated Completed-Round Jumps</span>
                  <ClayChip tone="brand">Exhibition ({exhibitionJumps.length})</ClayChip>
                </div>

                <div className="grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {exhibitionJumps.map((item) => (
                    <button
                      key={item.showcase_id}
                      type="button"
                      onClick={() => onJumpShowcase(item)}
                      className="clay-button group flex min-h-11 min-w-0 items-center justify-between gap-2 rounded-[16px] px-3.5 py-2 text-left cursor-pointer"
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
                        className="h-3.5 w-3.5 shrink-0 text-[#7856E8] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                      />
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            {standaloneScenarios.length > 0 ? (
              <div className="rounded-[20px] bg-[#ECE8F7]/85 p-3.5 shadow-[inset_0_2px_5px_rgba(95,86,138,0.16)]">
                <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#615D78]">
                    Independent Synthetic Validation Scenarios
                  </span>
                  <ClayChip tone="neutral">
                    Separate Fixtures ({standaloneScenarios.length})
                  </ClayChip>
                </div>

                <div className="flex flex-wrap gap-2">
                  {standaloneScenarios.map((item) => (
                    <button
                      key={item.showcase_id}
                      type="button"
                      onClick={() => onJumpShowcase(item)}
                      className="clay-button inline-flex min-h-9 max-w-full items-center gap-1.5 rounded-full px-3 py-1.5 text-left text-[11px] font-semibold text-[#24233B] cursor-pointer"
                    >
                      <span className="truncate">{item.title}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </ClayCard>
    </section>
  );
}
