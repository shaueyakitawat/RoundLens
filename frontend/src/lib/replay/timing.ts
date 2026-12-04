import type { ReplayEventDto, TimingMode } from "@/types/api";

export const SIMULATED_EVENT_INTERVAL_MS = 1600;
export const MIN_EVENT_PACING_MS = 180;
export const MAX_EVENT_PACING_MS = 6000;
export const BUY_PHASE_TICK_MS = 250;

export function computeNextEventDelayMs(params: {
  prevEvent: ReplayEventDto | null;
  nextEvent: ReplayEventDto | null;
  timingMode: TimingMode;
  speed: number;
}): number {
  const safeSpeed = Math.max(0.5, params.speed);

  if (
    params.timingMode === "RECORDED_TIMESTAMPS" &&
    params.nextEvent?.elapsed_seconds !== null &&
    params.nextEvent?.elapsed_seconds !== undefined
  ) {
    const nextSec = params.nextEvent.elapsed_seconds;
    const prevSec = params.prevEvent?.elapsed_seconds ?? 0;
    const deltaSec = Math.max(0, nextSec - prevSec);
    const scaledMs = (deltaSec * 1000) / safeSpeed;
    return Math.min(MAX_EVENT_PACING_MS, Math.max(MIN_EVENT_PACING_MS, Math.round(scaledMs)));
  }

  const simulatedMs = SIMULATED_EVENT_INTERVAL_MS / safeSpeed;
  return Math.max(MIN_EVENT_PACING_MS, Math.round(simulatedMs));
}

export function formatElapsedTime(
  seconds: number | null | undefined,
  timingMode: TimingMode
): string {
  if (
    timingMode !== "RECORDED_TIMESTAMPS" ||
    seconds === null ||
    seconds === undefined ||
    !Number.isFinite(seconds)
  ) {
    return "Sim. order";
  }
  return `${seconds.toFixed(1)}s`;
}
