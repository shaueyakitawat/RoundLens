"use client";

import {
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
} from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { DemoConfigDto, RoundNavigationResponse } from "@/types/api";

interface ReplayTransportProps {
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
}

export function ReplayTransport({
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
}: ReplayTransportProps) {
  const speeds = demoConfig?.playback_speeds ?? [1, 2, 4, 8];
  const rounds = navigation?.rounds ?? [];
  const currentRoundIdx = rounds.findIndex((r) => r.round_number === state.roundNumber);
  const hasPrev = currentRoundIdx > 0;
  const hasNext = currentRoundIdx >= 0 && currentRoundIdx < rounds.length - 1;

  const isPlayable = state.lifecycle === "READY" || state.lifecycle === "MATCH_COMPLETE";
  const canPauseResume =
    state.lifecycle === "ROUND_ACTIVE" || state.lifecycle === "BUY_PHASE";

  return (
    <section
      aria-label="Replay controls and round navigation"
      className="clay-card px-4 py-3 sm:px-5 sm:py-3.5"
    >
      <div className="space-y-2.5">
        {/* Top Row: Play/Pause, Round Skip, Speed & Utility Actions */}
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2">
            {isPlayable ? (
              <ClayButton variant="primary" size="md" onClick={onStartReplay}>
                <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                <span>{state.lifecycle === "MATCH_COMPLETE" ? "Replay match" : "Play"}</span>
              </ClayButton>
            ) : canPauseResume ? (
              state.isPaused ? (
                <ClayButton variant="primary" size="md" onClick={onResume}>
                  <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                  <span>Resume</span>
                </ClayButton>
              ) : (
                <ClayButton variant="primary" size="md" onClick={onPause}>
                  <Pause className="h-4 w-4" aria-hidden="true" />
                  <span>Pause</span>
                </ClayButton>
              )
            ) : null}

            <ClayButton
              variant="secondary"
              size="sm"
              disabled={!hasPrev}
              aria-label="Previous round"
              onClick={onPreviousRound}
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              <span>Prev</span>
            </ClayButton>

            {state.lifecycle === "BUY_PHASE" && hasNext ? (
              <ClayButton
                variant="soft"
                size="sm"
                aria-label="Skip buy phase"
                onClick={onNextRound}
              >
                <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Skip buy phase</span>
              </ClayButton>
            ) : (
              <ClayButton
                variant="secondary"
                size="sm"
                disabled={!hasNext}
                aria-label="Next round"
                onClick={onNextRound}
              >
                <span>Next</span>
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </ClayButton>
            )}

            <ClayButton
              variant="ghost"
              size="sm"
              aria-label="Restart current round"
              onClick={onRestartRound}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Restart round</span>
            </ClayButton>

            <ClayButton
              variant="ghost"
              size="sm"
              aria-label="Restart full replay"
              onClick={onRestartReplay}
            >
              <span>Replay match</span>
            </ClayButton>
          </div>

          {/* Tactile Speed Control */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-[#555B66]">Speed</span>
            <div
              role="group"
              aria-label="Playback speed"
              className="inline-flex items-center gap-1 rounded-full border border-[#E3E4E0] bg-[#EAEBE7] p-0.5 shadow-[inset_0_1px_3px_rgba(32,35,45,0.1)]"
            >
              {speeds.map((spd) => {
                const active = state.speed === spd;
                return (
                  <button
                    key={spd}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onSetSpeed(spd)}
                    className={`min-h-8 min-w-[2.4rem] rounded-full px-2.5 text-xs font-bold transition-all cursor-pointer ${
                      active
                        ? "clay-primary text-white"
                        : "text-[#555B66] hover:text-[#20232D]"
                    }`}
                  >
                    {spd}x
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Middle Row: Integrated Scrubber + Neutral Round Navigation */}
        <div className="grid gap-3 border-t border-[#E3E4E0] pt-3 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
          <div className="flex items-center gap-3">
            <label
              htmlFor="event-cursor-seek"
              className="shrink-0 text-xs font-semibold text-[#555B66]"
            >
              Round timeline
            </label>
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
            <span className="shrink-0 font-mono text-xs font-semibold text-[#20232D] tabular-nums">
              {state.displayedCursor} / {state.totalCompetitiveEvents}
            </span>
          </div>

          {rounds.length > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5">
              {rounds.map((r) => {
                const current = state.roundNumber === r.round_number;
                return (
                  <button
                    key={r.round_number}
                    type="button"
                    onClick={() => onSelectRound(r.round_number)}
                    className={`min-h-9 min-w-[2.35rem] rounded-full px-2.5 text-xs font-bold transition-all cursor-pointer ${
                      current
                        ? "clay-primary text-white"
                        : "border border-[#D9DBD5] bg-[#F8F8F6] text-[#555B66] hover:bg-white hover:text-[#20232D]"
                    }`}
                  >
                    R{r.round_number}
                  </button>
                );
              })}
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
}
