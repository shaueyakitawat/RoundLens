import type {
  CompletedRoundAnalysisDto,
  ExplanationDeliverableDto,
  ObjectiveSnapshotDto,
  PlayerLifeState,
  ReplayEventDto,
  RoundEventsResponse,
  RoundStartStateDto,
  StateQuality,
  TimingMode,
} from "@/types/api";

export type ReplayLifecycle =
  | "LOADING"
  | "READY"
  | "ROUND_ACTIVE"
  | "ROUND_COMPLETE"
  | "BUY_PHASE"
  | "MATCH_COMPLETE"
  | "ERROR";

export type ReplayPlaybackMode = "ORDINARY" | "DEMO_JUMP";

export interface ReplayErrorState {
  errorCode: string;
  message: string;
  requestId: string | null;
  status: number;
}

export interface ReplayMachineState {
  lifecycle: ReplayLifecycle;
  sessionGeneration: number;
  cursorEpoch: number;
  matchId: string | null;
  mapId: string | null;
  roundNumber: number;
  orderedRoundNumbers: number[];
  playbackMode: ReplayPlaybackMode;
  isPaused: boolean;
  isBuffering: boolean;
  speed: number;
  buyPhaseWindowSeconds: number;
  buyPhaseRemainingSeconds: number;
  roundStart: RoundStartStateDto | null;
  timingMode: TimingMode;
  totalCompetitiveEvents: number;
  displayedCursor: number;
  events: ReplayEventDto[];
  currentPlayerStates: Record<string, PlayerLifeState>;
  currentActiveCounts: Record<string, number | null>;
  currentSurvivingCounts: Record<string, number | null>;
  currentStateQuality: StateQuality;
  objectiveContext: ObjectiveSnapshotDto;
  roundLimitations: string[];
  completedAnalysis: CompletedRoundAnalysisDto | null;
  explanation: ExplanationDeliverableDto | null;
  explanationError: ReplayErrorState | null;
  error: ReplayErrorState | null;
  isEvidenceOpen: boolean;
  highlightedEventId: string | null;
}

export function isLastNavigationRound(state: Pick<ReplayMachineState, "roundNumber" | "orderedRoundNumbers">): boolean {
  if (state.orderedRoundNumbers.length === 0) return true;
  const idx = state.orderedRoundNumbers.indexOf(state.roundNumber);
  return idx < 0 || idx >= state.orderedRoundNumbers.length - 1;
}

export function getNavigationPosition(
  state: Pick<ReplayMachineState, "roundNumber" | "orderedRoundNumbers">
): { index: number; total: number } {
  const total = state.orderedRoundNumbers.length;
  const idx = state.orderedRoundNumbers.indexOf(state.roundNumber);
  return {
    index: idx >= 0 ? idx + 1 : 1,
    total: total > 0 ? total : 1,
  };
}

export function createInitialReplayState(
  defaultSpeed = 4,
  buyPhaseWindowSeconds = 30
): ReplayMachineState {
  return {
    lifecycle: "LOADING",
    sessionGeneration: 1,
    cursorEpoch: 1,
    matchId: null,
    mapId: null,
    roundNumber: 1,
    orderedRoundNumbers: [],
    playbackMode: "ORDINARY",
    isPaused: false,
    isBuffering: false,
    speed: defaultSpeed,
    buyPhaseWindowSeconds,
    buyPhaseRemainingSeconds: buyPhaseWindowSeconds,
    roundStart: null,
    timingMode: "ORDER_BASED_SIMULATION",
    totalCompetitiveEvents: 0,
    displayedCursor: 0,
    events: [],
    currentPlayerStates: {},
    currentActiveCounts: {},
    currentSurvivingCounts: {},
    currentStateQuality: "RELIABLE",
    objectiveContext: {
      status: "NOT_PLANTED",
      site: null,
      is_post_plant: false,
    },
    roundLimitations: [],
    completedAnalysis: null,
    explanation: null,
    explanationError: null,
    error: null,
    isEvidenceOpen: false,
    highlightedEventId: null,
  };
}

export type ReplayAction =
  | {
      type: "BEGIN_SESSION";
      sessionGeneration?: number;
      matchId: string;
      mapId: string;
      roundNumber: number;
      orderedRoundNumbers?: number[];
      playbackMode?: ReplayPlaybackMode;
      speed?: number;
      buyPhaseWindowSeconds?: number;
    }
  | {
      type: "ROUND_LOADED";
      sessionGeneration: number;
      mapId: string;
      orderedRoundNumbers: number[];
      roundStart: RoundStartStateDto;
      initialEvents: RoundEventsResponse;
      autoStart?: boolean;
    }
  | {
      type: "START_PLAYBACK";
    }
  | {
      type: "PAUSE";
    }
  | {
      type: "RESUME";
    }
  | {
      type: "SET_SPEED";
      speed: number;
    }
  | {
      type: "SET_BUFFERING";
      sessionGeneration: number;
      cursorEpoch?: number;
      isBuffering: boolean;
    }
  | {
      type: "BEGIN_SEEK";
      sessionGeneration: number;
      cursorEpoch: number;
      targetCursor: number;
    }
  | {
      type: "APPLY_EVENTS_SLICE";
      sessionGeneration: number;
      cursorEpoch: number;
      expectedCursor?: number;
      response: RoundEventsResponse;
      mode: "APPEND" | "REPLACE";
    }
  | {
      type: "COMPLETE_ROUND_STREAM";
      sessionGeneration: number;
    }
  | {
      type: "APPLY_COMPLETED_OUTCOME";
      sessionGeneration: number;
      analysis: CompletedRoundAnalysisDto;
    }
  | {
      type: "APPLY_EXPLANATION";
      sessionGeneration: number;
      explanation: ExplanationDeliverableDto;
    }
  | {
      type: "CLEAR_EXPLANATION_ERROR";
      sessionGeneration: number;
    }
  | {
      type: "EXPLANATION_FAILED";
      sessionGeneration: number;
      error: ReplayErrorState;
    }
  | {
      type: "TICK_BUY_PHASE";
      elapsedSeconds: number;
    }
  | {
      type: "FINISH_BUY_PHASE";
    }
  | {
      type: "SESSION_FAILED";
      sessionGeneration?: number;
      error: ReplayErrorState;
    }
  | {
      type: "SET_EVIDENCE_OPEN";
      open: boolean;
    }
  | {
      type: "HIGHLIGHT_EVENT";
      eventId: string | null;
    };

export function mergeUniqueEvents(
  existing: ReplayEventDto[],
  incoming: ReplayEventDto[]
): ReplayEventDto[] {
  const byId = new Map<string, ReplayEventDto>();
  for (const ev of existing) {
    byId.set(ev.event_id, ev);
  }
  for (const ev of incoming) {
    byId.set(ev.event_id, ev);
  }
  return Array.from(byId.values()).sort(
    (a, b) => a.sequence_index - b.sequence_index || a.event_id.localeCompare(b.event_id)
  );
}

export function replayReducer(
  state: ReplayMachineState,
  action: ReplayAction
): ReplayMachineState {
  switch (action.type) {
    case "BEGIN_SESSION": {
      const nextGen = action.sessionGeneration ?? state.sessionGeneration + 1;
      return {
        ...state,
        lifecycle: "LOADING",
        sessionGeneration: nextGen,
        cursorEpoch: state.cursorEpoch + 1,
        matchId: action.matchId,
        mapId: action.mapId,
        roundNumber: action.roundNumber,
        orderedRoundNumbers: action.orderedRoundNumbers ?? state.orderedRoundNumbers,
        playbackMode: action.playbackMode ?? "ORDINARY",
        isPaused: false,
        isBuffering: false,
        speed: action.speed ?? state.speed,
        buyPhaseWindowSeconds:
          action.buyPhaseWindowSeconds ?? state.buyPhaseWindowSeconds,
        buyPhaseRemainingSeconds:
          action.buyPhaseWindowSeconds ?? state.buyPhaseWindowSeconds,
        roundStart: null,
        totalCompetitiveEvents: 0,
        displayedCursor: 0,
        events: [],
        currentPlayerStates: {},
        currentActiveCounts: {},
        currentSurvivingCounts: {},
        currentStateQuality: "RELIABLE",
        objectiveContext: {
          status: "NOT_PLANTED",
          site: null,
          is_post_plant: false,
        },
        roundLimitations: [],
        completedAnalysis: null,
        explanation: null,
        explanationError: null,
        error: null,
        isEvidenceOpen: false,
        highlightedEventId: null,
      };
    }

    case "ROUND_LOADED": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      const { roundStart, initialEvents } = action;
      if (
        roundStart.match_id !== state.matchId ||
        roundStart.round_number !== state.roundNumber
      ) {
        return state;
      }
      const isJump = state.playbackMode === "DEMO_JUMP";
      const nextLifecycle: ReplayLifecycle = isJump
        ? "ROUND_COMPLETE"
        : action.autoStart
        ? "ROUND_ACTIVE"
        : "READY";

      return {
        ...state,
        lifecycle: nextLifecycle,
        mapId: action.mapId,
        orderedRoundNumbers: action.orderedRoundNumbers,
        isPaused: false,
        isBuffering: false,
        roundStart,
        timingMode: initialEvents.timing_mode,
        totalCompetitiveEvents: initialEvents.total_competitive_events,
        displayedCursor: initialEvents.cursor_applied,
        events: mergeUniqueEvents([], initialEvents.events),
        currentPlayerStates: initialEvents.current_player_states,
        currentActiveCounts: initialEvents.current_active_player_counts,
        currentSurvivingCounts: initialEvents.current_surviving_player_counts,
        currentStateQuality: initialEvents.current_state_quality,
        objectiveContext: initialEvents.objective_context,
        roundLimitations: initialEvents.limitations,
        completedAnalysis: null,
        explanation: null,
        explanationError: null,
        error: null,
      };
    }

    case "START_PLAYBACK": {
      if (state.lifecycle !== "READY") {
        return state;
      }
      if (state.displayedCursor >= state.totalCompetitiveEvents) {
        return {
          ...state,
          lifecycle: "ROUND_COMPLETE",
          isPaused: false,
        };
      }
      return {
        ...state,
        lifecycle: "ROUND_ACTIVE",
        isPaused: false,
      };
    }

    case "PAUSE": {
      if (state.lifecycle !== "ROUND_ACTIVE" && state.lifecycle !== "BUY_PHASE") {
        return state;
      }
      return {
        ...state,
        isPaused: true,
      };
    }

    case "RESUME": {
      if (state.lifecycle !== "ROUND_ACTIVE" && state.lifecycle !== "BUY_PHASE") {
        return state;
      }
      return {
        ...state,
        isPaused: false,
      };
    }

    case "SET_SPEED": {
      return {
        ...state,
        speed: action.speed,
      };
    }

    case "SET_BUFFERING": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      if (
        action.cursorEpoch !== undefined &&
        action.cursorEpoch !== state.cursorEpoch
      ) {
        return state;
      }
      return {
        ...state,
        isBuffering: action.isBuffering,
      };
    }

    case "BEGIN_SEEK": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      const rewoundBeforeEnd = action.targetCursor < state.totalCompetitiveEvents;
      return {
        ...state,
        cursorEpoch: action.cursorEpoch,
        isBuffering: true,
        ...(rewoundBeforeEnd
          ? {
              lifecycle:
                state.lifecycle === "READY" ? "READY" : "ROUND_ACTIVE",
              completedAnalysis: null,
              explanation: null,
              explanationError: null,
              isEvidenceOpen: false,
              highlightedEventId: null,
            }
          : {}),
      };
    }

    case "APPLY_EVENTS_SLICE": {
      if (
        action.sessionGeneration !== state.sessionGeneration ||
        action.cursorEpoch !== state.cursorEpoch
      ) {
        return state;
      }
      const { response, mode } = action;
      if (
        response.match_id !== state.matchId ||
        response.map_id !== state.mapId ||
        response.round_number !== state.roundNumber
      ) {
        return state;
      }
      if (
        action.expectedCursor !== undefined &&
        response.cursor_applied !== action.expectedCursor
      ) {
        return state;
      }
      const nextEvents =
        mode === "REPLACE"
          ? mergeUniqueEvents([], response.events)
          : mergeUniqueEvents(state.events, response.events);
      const reachedEnd = response.cursor_applied >= response.total_competitive_events;
      const nextLifecycle: ReplayLifecycle =
        mode === "REPLACE" && !reachedEnd && state.lifecycle !== "READY"
          ? "ROUND_ACTIVE"
          : state.lifecycle;

      return {
        ...state,
        lifecycle: nextLifecycle,
        isBuffering: false,
        timingMode: response.timing_mode,
        totalCompetitiveEvents: response.total_competitive_events,
        displayedCursor: response.cursor_applied,
        events: nextEvents,
        currentPlayerStates: response.current_player_states,
        currentActiveCounts: response.current_active_player_counts,
        currentSurvivingCounts: response.current_surviving_player_counts,
        currentStateQuality: response.current_state_quality,
        objectiveContext: response.objective_context,
        roundLimitations: response.limitations,
        completedAnalysis: reachedEnd ? state.completedAnalysis : null,
        explanation: reachedEnd ? state.explanation : null,
        explanationError: reachedEnd ? state.explanationError : null,
        isEvidenceOpen: reachedEnd ? state.isEvidenceOpen : false,
        highlightedEventId: reachedEnd ? state.highlightedEventId : null,
      };
    }

    case "COMPLETE_ROUND_STREAM": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      return {
        ...state,
        lifecycle: "ROUND_COMPLETE",
        isBuffering: false,
        isPaused: false,
      };
    }

    case "APPLY_COMPLETED_OUTCOME": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      if (
        action.analysis.match_id !== state.matchId ||
        action.analysis.round_number !== state.roundNumber
      ) {
        return state;
      }
      return {
        ...state,
        lifecycle: "BUY_PHASE",
        completedAnalysis: action.analysis,
        buyPhaseRemainingSeconds: state.buyPhaseWindowSeconds,
      };
    }

    case "APPLY_EXPLANATION": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      if (
        action.explanation.match_id !== state.matchId ||
        action.explanation.round_number !== state.roundNumber
      ) {
        return state;
      }
      if (
        state.lifecycle !== "ROUND_COMPLETE" &&
        state.lifecycle !== "BUY_PHASE" &&
        state.lifecycle !== "MATCH_COMPLETE"
      ) {
        return state;
      }
      return {
        ...state,
        explanation: action.explanation,
        explanationError: null,
      };
    }

    case "CLEAR_EXPLANATION_ERROR": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      return {
        ...state,
        explanationError: null,
      };
    }

    case "EXPLANATION_FAILED": {
      if (action.sessionGeneration !== state.sessionGeneration) {
        return state;
      }
      return {
        ...state,
        explanationError: action.error,
      };
    }

    case "TICK_BUY_PHASE": {
      if (state.lifecycle !== "BUY_PHASE" || state.isPaused) {
        return state;
      }
      // Pause buy-phase countdown while waiting on an in-flight explanation for an eligible round
      // unless it's a normal silent or errored state, so spectators get full reading time.
      const remaining = Math.max(0, state.buyPhaseRemainingSeconds - action.elapsedSeconds);
      if (remaining === 0) {
        if (state.playbackMode === "DEMO_JUMP") {
          return {
            ...state,
            buyPhaseRemainingSeconds: 0,
            isPaused: true,
          };
        }
        return {
          ...state,
          buyPhaseRemainingSeconds: 0,
          lifecycle: isLastNavigationRound(state) ? "MATCH_COMPLETE" : "BUY_PHASE",
        };
      }
      return {
        ...state,
        buyPhaseRemainingSeconds: remaining,
      };
    }

    case "FINISH_BUY_PHASE": {
      if (isLastNavigationRound(state)) {
        return {
          ...state,
          lifecycle: "MATCH_COMPLETE",
          buyPhaseRemainingSeconds: 0,
          isPaused: false,
        };
      }
      return state;
    }

    case "SESSION_FAILED": {
      if (
        action.sessionGeneration !== undefined &&
        action.sessionGeneration !== state.sessionGeneration
      ) {
        return state;
      }
      return {
        ...state,
        lifecycle: "ERROR",
        isBuffering: false,
        error: action.error,
      };
    }

    case "SET_EVIDENCE_OPEN": {
      if (
        action.open &&
        state.lifecycle !== "BUY_PHASE" &&
        state.lifecycle !== "ROUND_COMPLETE" &&
        state.lifecycle !== "MATCH_COMPLETE"
      ) {
        return state;
      }
      return {
        ...state,
        isEvidenceOpen: action.open,
        highlightedEventId: action.open ? state.highlightedEventId : null,
      };
    }

    case "HIGHLIGHT_EVENT": {
      return {
        ...state,
        highlightedEventId: action.eventId,
      };
    }
  }
}
