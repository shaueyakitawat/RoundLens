"use client";

import {
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  Sparkles,
} from "lucide-react";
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
  const currentRoundIdx = rounds.findIndex(
    (r) => r.round_number === state.roundNumber
  );
  const hasPrev = currentRoundIdx > 0;
  const hasNext = currentRoundIdx >= 0 && currentRoundIdx < rounds.length - 1;

  const isPlayable = state.lifecycle === "READY" || state.lifecycle === "MATCH_COMPLETE";
  const canPauseResume =
    state.lifecycle === "ROUND_ACTIVE" || state.lifecycle === "BUY_PHASE";

  const exhibitionShowcase = (demoConfig?.showcase_scenarios ?? []).filter(
    (s) => s.match_id === demoConfig?.default_match_id
  );
  const standaloneScenarios = (demoConfig?.showcase_scenarios ?? []).filter(
    (s) => s.match_id !== demoConfig?.default_match_id
  );

  return (
    <section
      aria-label="Replay controls and round navigation"
      className="space-y-4 rounded-xl border border-[#262D3B] bg-[#141820] p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        {/* Primary transport buttons */}
        <div className="flex flex-wrap items-center gap-2">
          {isPlayable ? (
            <button
              type="button"
              onClick={onStartReplay}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#FF4655] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#E03B49] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
            >
              <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
              {state.lifecycle === "MATCH_COMPLETE" ? "Replay Match" : "Play"}
            </button>
          ) : canPauseResume ? (
            state.isPaused ? (
              <button
                type="button"
                onClick={onResume}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#FF4655] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#E03B49] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
              >
                <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
                Resume
              </button>
            ) : (
              <button
                type="button"
                onClick={onPause}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#1B202A] px-3.5 py-2 text-xs font-semibold text-[#F3F4F6] hover:border-[#FF4655]/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
              >
                <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                Pause
              </button>
            )
          ) : null}

          <button
            type="button"
            onClick={onRestartRound}
            aria-label="Restart current round"
            className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-2 text-xs font-medium text-[#D1D5DB] hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Restart Round</span>
          </button>

          <button
            type="button"
            onClick={onRestartReplay}
            aria-label="Restart full replay"
            className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-2 text-xs font-medium text-[#D1D5DB] hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
          >
            <span>Restart Match</span>
          </button>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onPreviousRound}
              disabled={!hasPrev}
              aria-label="Previous round"
              className="inline-flex items-center gap-1 rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-2 text-xs font-medium text-[#D1D5DB] hover:text-white disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Prev</span>
            </button>
            <button
              type="button"
              onClick={onNextRound}
              disabled={!hasNext && state.lifecycle !== "BUY_PHASE"}
              aria-label="Next round"
              className="inline-flex items-center gap-1 rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-2 text-xs font-medium text-[#D1D5DB] hover:text-white disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
            >
              <span className="hidden sm:inline">
                {state.lifecycle === "BUY_PHASE" && hasNext ? "Skip Buy Phase" : "Next"}
              </span>
              {state.lifecycle === "BUY_PHASE" && hasNext ? (
                <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {/* Speed selector */}
        <div className="flex items-center gap-1.5" role="group" aria-label="Playback speed">
          <span className="text-xs text-[#9CA3AF]">Speed:</span>
          {speeds.map((sp) => (
            <button
              key={sp}
              type="button"
              onClick={() => onSetSpeed(sp)}
              aria-pressed={state.speed === sp}
              className={`rounded px-2 py-1 font-mono text-xs font-medium tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655] ${
                state.speed === sp
                  ? "bg-[#FF4655] text-white"
                  : "border border-[#262D3B] bg-[#1B202A] text-[#D1D5DB] hover:text-white"
              }`}
            >
              {sp}x
            </button>
          ))}
        </div>
      </div>

      {/* Event cursor seek */}
      {state.totalCompetitiveEvents > 0 && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-xs text-[#9CA3AF] tabular-nums">
            <label htmlFor="event-cursor-seek">Event Timeline Position</label>
            <span className="font-mono">
              {state.displayedCursor} / {state.totalCompetitiveEvents}
            </span>
          </div>
          <input
            id="event-cursor-seek"
            type="range"
            min={0}
            max={state.totalCompetitiveEvents}
            value={state.displayedCursor}
            onChange={(e) => void onSeekCursor(Number(e.target.value))}
            className="h-2 w-full cursor-pointer accent-[#FF4655]"
          />
        </div>
      )}

      {/* Ordinary round navigation (no spoiler trigger classifications on uncurated rounds) */}
      {rounds.length > 1 && (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-[#9CA3AF]">
            Match Rounds (Ordinary Playback — No Future Outcome Spoilers)
          </p>
          <div className="flex flex-nowrap gap-1.5 overflow-x-auto pb-1">
            {rounds.map((r) => {
              const active = r.round_number === state.roundNumber;
              return (
                <button
                  key={r.round_id}
                  type="button"
                  onClick={() => onSelectRound(r.round_number)}
                  aria-current={active ? "step" : undefined}
                  className={`shrink-0 rounded-md px-2.5 py-1.5 font-mono text-xs font-medium tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655] ${
                    active
                      ? "bg-[#FF4655] text-white"
                      : "border border-[#262D3B] bg-[#1B202A] text-[#D1D5DB] hover:border-[#374151] hover:text-white"
                  }`}
                >
                  R{r.round_number}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Curated Showcase Jumps */}
      {(exhibitionShowcase.length > 0 || standaloneScenarios.length > 0) && (
        <div className="space-y-2 border-t border-[#262D3B] pt-3">
          <div className="flex items-center gap-1.5 text-xs font-medium text-[#D1D5DB]">
            <Sparkles className="h-3.5 w-3.5 text-[#FF4655]" aria-hidden="true" />
            <span>Curated Completed-Round Jumps (Explicit DEMO_JUMP)</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {exhibitionShowcase.map((item) => (
              <button
                key={item.showcase_id}
                type="button"
                onClick={() => onJumpShowcase(item)}
                className="rounded-md border border-[#262D3B] bg-[#1B202A] px-2.5 py-1 text-left text-xs text-[#E5E7EB] hover:border-[#FF4655]/60 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
              >
                {item.title}
              </button>
            ))}
          </div>
          {standaloneScenarios.length > 0 && (
            <div className="pt-1">
              <p className="mb-1.5 text-[11px] text-[#9CA3AF]">
                Independent Synthetic Validation Scenarios (Separate Single-Round Fixtures):
              </p>
              <div className="flex flex-wrap gap-1.5">
                {standaloneScenarios.map((item) => (
                  <button
                    key={item.showcase_id}
                    type="button"
                    onClick={() => onJumpShowcase(item)}
                    className="rounded-md border border-[#262D3B] bg-[#0B0D12] px-2.5 py-1 text-left text-xs text-[#D1D5DB] hover:border-[#38BDF8]/60 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
                  >
                    {item.title}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
