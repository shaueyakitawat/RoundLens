"use client";

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { COLD_START_TIMEOUT_MS, RoundLensApiError, roundLensApi } from "@/lib/api/client";
import {
  createInitialReplayState,
  isLastNavigationRound,
  replayReducer,
  type ReplayErrorState,
  type ReplayMachineState,
  type ReplayPlaybackMode,
} from "@/lib/replay/stateMachine";
import { BUY_PHASE_TICK_MS, computeNextEventDelayMs } from "@/lib/replay/timing";
import type {
  DemoConfigDto,
  DemoShowcaseItemDto,
  EvaluationStatusDto,
  FreshRegenerateResponseDto,
  MatchDetailDto,
  MatchSummaryDto,
  ReplayEventDto,
  RoundEventsResponse,
  RoundNavigationResponse,
} from "@/types/api";

function toErrorState(err: unknown): ReplayErrorState {
  if (err instanceof RoundLensApiError) {
    return {
      errorCode: err.errorCode,
      message: err.message,
      requestId: err.requestId,
      status: err.status,
    };
  }
  return {
    errorCode: "UNEXPECTED_ERROR",
    message: err instanceof Error ? err.message : "Unexpected client error.",
    requestId: null,
    status: 0,
  };
}

export interface FreshGenerationUiState {
  isGenerating: boolean;
  response: FreshRegenerateResponseDto | null;
  errorMessage: string | null;
}

export interface UseReplaySessionResult {
  demoConfig: DemoConfigDto | null;
  matches: MatchSummaryDto[];
  matchDetail: MatchDetailDto | null;
  navigation: RoundNavigationResponse | null;
  evaluation: EvaluationStatusDto | null;
  evaluationError: ReplayErrorState | null;
  isBackendWaking: boolean;
  state: ReplayMachineState;
  freshGeneration?: FreshGenerationUiState;
  startReplay: () => void;
  pause: () => void;
  resume: () => void;
  setSpeed: (speed: number) => void;
  seekToCursor: (cursor: number) => Promise<void>;
  restartRound: () => void;
  restartReplay: () => void;
  previousRound: () => void;
  nextRound: () => void;
  selectRound: (roundNumber: number, autoStart?: boolean) => void;
  selectMatch: (matchId: string) => void;
  jumpToShowcase: (item: DemoShowcaseItemDto) => void;
  retryCurrent: () => void;
  retryExplanation: () => void;
  regenerateExplanation?: () => void;
  retryEvaluation: () => void;
  setEvidenceOpen: (open: boolean) => void;
  highlightEvent: (eventId: string | null) => void;
}

export function useReplaySession(): UseReplaySessionResult {
  const [demoConfig, setDemoConfig] = useState<DemoConfigDto | null>(null);
  const [matches, setMatches] = useState<MatchSummaryDto[]>([]);
  const [matchDetail, setMatchDetail] = useState<MatchDetailDto | null>(null);
  const [navigation, setNavigation] = useState<RoundNavigationResponse | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationStatusDto | null>(null);
  const [evaluationError, setEvaluationError] = useState<ReplayErrorState | null>(null);
  const [isBackendWaking, setIsBackendWaking] = useState<boolean>(false);
  const [freshLoadingKey, setFreshLoadingKey] = useState<string | null>(null);
  const [freshByRound, setFreshByRound] = useState<
    Record<string, { response: FreshRegenerateResponseDto | null; errorMessage: string | null }>
  >({});
  const freshAbortRef = useRef<AbortController | null>(null);

  const [state, dispatch] = useReducer(replayReducer, undefined, () =>
    createInitialReplayState(4, 30)
  );

  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  const sessionGenRef = useRef(state.sessionGeneration);
  const cursorEpochRef = useRef(state.cursorEpoch);

  // Separate AbortControllers for session loading, active playback, evaluation, and round completion
  const sessionAbortRef = useRef<AbortController | null>(null);
  const playbackAbortRef = useRef<AbortController | null>(null);
  const completionAbortRef = useRef<AbortController | null>(null);
  const evaluationAbortRef = useRef<AbortController | null>(null);
  const completionStartedForGenRef = useRef<number | null>(null);

  const matchCacheRef = useRef<
    Map<string, { detail: MatchDetailDto; nav: RoundNavigationResponse }>
  >(new Map());
  const prefetchedNextRef = useRef<{
    sessionGeneration: number;
    cursorEpoch: number;
    targetCursor: number;
    response: RoundEventsResponse;
  } | null>(null);

  const cancelPlaybackAndSeek = useCallback(() => {
    if (playbackAbortRef.current) {
      playbackAbortRef.current.abort();
      playbackAbortRef.current = null;
    }
    prefetchedNextRef.current = null;
  }, []);

  const cancelCompletion = useCallback(() => {
    if (completionAbortRef.current) {
      completionAbortRef.current.abort();
      completionAbortRef.current = null;
    }
    completionStartedForGenRef.current = null;
  }, []);

  const cancelFreshGeneration = useCallback(() => {
    if (freshAbortRef.current) {
      freshAbortRef.current.abort();
      freshAbortRef.current = null;
    }
    setFreshLoadingKey(null);
  }, []);

  const cancelAllRequests = useCallback(() => {
    if (sessionAbortRef.current) {
      sessionAbortRef.current.abort();
      sessionAbortRef.current = null;
    }
    cancelPlaybackAndSeek();
    cancelCompletion();
    cancelFreshGeneration();
  }, [cancelCompletion, cancelFreshGeneration, cancelPlaybackAndSeek]);

  const fetchExplanationOnly = useCallback(
    async (params: {
      sessionGeneration: number;
      matchId: string;
      mapId: string;
      roundNumber: number;
      playbackMode: ReplayPlaybackMode;
      signal: AbortSignal;
    }) => {
      const expCtx = params.playbackMode === "DEMO_JUMP" ? "DEMO_JUMP" : "BUY_PHASE";
      try {
        const explanation = await roundLensApi.postRoundExplanation(
          params.matchId,
          params.mapId,
          params.roundNumber,
          expCtx,
          params.signal
        );
        if (
          params.signal.aborted ||
          sessionGenRef.current !== params.sessionGeneration
        ) {
          return;
        }
        dispatch({
          type: "APPLY_EXPLANATION",
          sessionGeneration: params.sessionGeneration,
          explanation,
        });
      } catch (err) {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        if (sessionGenRef.current !== params.sessionGeneration) return;
        dispatch({
          type: "EXPLANATION_FAILED",
          sessionGeneration: params.sessionGeneration,
          error: toErrorState(err),
        });
      }
    },
    []
  );

  const triggerRoundCompletion = useCallback(
    async (params: {
      sessionGeneration: number;
      matchId: string;
      mapId: string;
      roundNumber: number;
      playbackMode: ReplayPlaybackMode;
    }) => {
      if (completionStartedForGenRef.current === params.sessionGeneration) {
        return;
      }
      completionStartedForGenRef.current = params.sessionGeneration;
      if (completionAbortRef.current) {
        completionAbortRef.current.abort();
      }
      const controller = new AbortController();
      completionAbortRef.current = controller;

      const ctx = params.playbackMode === "DEMO_JUMP" ? "DEMO_JUMP" : "ROUND_COMPLETE";
      try {
        const analysis = await roundLensApi.getRoundAnalysis(
          params.matchId,
          params.mapId,
          params.roundNumber,
          ctx,
          controller.signal
        );
        if (
          controller.signal.aborted ||
          sessionGenRef.current !== params.sessionGeneration
        ) {
          return;
        }
        dispatch({
          type: "APPLY_COMPLETED_OUTCOME",
          sessionGeneration: params.sessionGeneration,
          analysis,
        });

        await fetchExplanationOnly({
          ...params,
          signal: controller.signal,
        });
      } catch (err) {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        if (sessionGenRef.current !== params.sessionGeneration) return;
        dispatch({
          type: "SESSION_FAILED",
          sessionGeneration: params.sessionGeneration,
          error: toErrorState(err),
        });
      }
    },
    [fetchExplanationOnly]
  );

  const resolveMatchBundle = useCallback(
    async (matchId: string, signal: AbortSignal) => {
      const existing = matchCacheRef.current.get(matchId);
      if (existing) {
        return existing;
      }
      const detail = await roundLensApi.getMatchDetail(matchId, signal);
      const resolvedMapId = detail.maps[0]?.map_id;
      if (!resolvedMapId) {
        throw new RoundLensApiError({
          status: 404,
          errorCode: "UNKNOWN_MAP",
          message: `No map registered for match ${matchId}.`,
        });
      }
      const nav = await roundLensApi.getRoundNavigation(
        matchId,
        resolvedMapId,
        signal
      );
      const entry = { detail, nav };
      matchCacheRef.current.set(matchId, entry);
      return entry;
    },
    []
  );

  const loadSessionRound = useCallback(
    async (params: {
      matchId: string;
      mapId?: string;
      roundNumber?: number;
      playbackMode?: ReplayPlaybackMode;
      autoStart?: boolean;
      speed?: number;
      buyPhaseWindowSeconds?: number;
    }) => {
      cancelAllRequests();
      const controller = new AbortController();
      sessionAbortRef.current = controller;

      const nextGen = sessionGenRef.current + 1;
      sessionGenRef.current = nextGen;
      cursorEpochRef.current += 1;
      const mode = params.playbackMode ?? "ORDINARY";

      dispatch({
        type: "BEGIN_SESSION",
        sessionGeneration: nextGen,
        matchId: params.matchId,
        mapId: params.mapId ?? stateRef.current.mapId ?? "",
        roundNumber: params.roundNumber ?? 1,
        playbackMode: mode,
        speed: params.speed,
        buyPhaseWindowSeconds: params.buyPhaseWindowSeconds,
      });

      try {
        const cached = await resolveMatchBundle(params.matchId, controller.signal);
        if (controller.signal.aborted || sessionGenRef.current !== nextGen) {
          return;
        }

        const resolvedMapId = params.mapId ?? cached.detail.maps[0].map_id;
        const orderedRoundNumbers = cached.nav.rounds.map((r) => r.round_number);
        const resolvedRoundNumber =
          params.roundNumber !== undefined &&
          orderedRoundNumbers.includes(params.roundNumber)
            ? params.roundNumber
            : orderedRoundNumbers[0] ?? 1;

        setMatchDetail(cached.detail);
        setNavigation(cached.nav);

        // Ensure state carries the authoritative roundNumber/mapId/orderedRoundNumbers before ROUND_LOADED
        if (resolvedRoundNumber !== (params.roundNumber ?? 1)) {
          dispatch({
            type: "BEGIN_SESSION",
            sessionGeneration: nextGen,
            matchId: params.matchId,
            mapId: resolvedMapId,
            roundNumber: resolvedRoundNumber,
            orderedRoundNumbers,
            playbackMode: mode,
            speed: params.speed,
            buyPhaseWindowSeconds: params.buyPhaseWindowSeconds,
          });
        }

        const [roundStart, initialEvents] = await Promise.all([
          roundLensApi.getRoundStartState(
            params.matchId,
            resolvedMapId,
            resolvedRoundNumber,
            controller.signal
          ),
          roundLensApi.getRoundEvents(
            params.matchId,
            resolvedMapId,
            resolvedRoundNumber,
            { cursor: 0 },
            controller.signal
          ),
        ]);

        if (controller.signal.aborted || sessionGenRef.current !== nextGen) {
          return;
        }

        if (mode === "DEMO_JUMP") {
          const fullEvents =
            initialEvents.total_competitive_events > 0
              ? await roundLensApi.getRoundEvents(
                  params.matchId,
                  resolvedMapId,
                  resolvedRoundNumber,
                  { cursor: initialEvents.total_competitive_events },
                  controller.signal
                )
              : initialEvents;

          if (controller.signal.aborted || sessionGenRef.current !== nextGen) {
            return;
          }

          dispatch({
            type: "ROUND_LOADED",
            sessionGeneration: nextGen,
            mapId: resolvedMapId,
            orderedRoundNumbers,
            roundStart,
            initialEvents: fullEvents,
            autoStart: false,
          });

          await triggerRoundCompletion({
            sessionGeneration: nextGen,
            matchId: params.matchId,
            mapId: resolvedMapId,
            roundNumber: resolvedRoundNumber,
            playbackMode: "DEMO_JUMP",
          });
          return;
        }

        dispatch({
          type: "ROUND_LOADED",
          sessionGeneration: nextGen,
          mapId: resolvedMapId,
          orderedRoundNumbers,
          roundStart,
          initialEvents,
          autoStart: params.autoStart ?? false,
        });
      } catch (err) {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        if (sessionGenRef.current !== nextGen) return;
        dispatch({
          type: "SESSION_FAILED",
          sessionGeneration: nextGen,
          error: toErrorState(err),
        });
      }
    },
    [cancelAllRequests, resolveMatchBundle, triggerRoundCompletion]
  );

  const loadEvaluationOptional = useCallback(async () => {
    if (evaluationAbortRef.current) {
      evaluationAbortRef.current.abort();
    }
    const evalController = new AbortController();
    evaluationAbortRef.current = evalController;
    try {
      const ev = await roundLensApi.getEvaluationStatus(evalController.signal);
      if (evalController.signal.aborted) return;
      setEvaluation(ev);
      setEvaluationError(null);
    } catch (err) {
      if (err instanceof RoundLensApiError && err.isAborted) return;
      setEvaluationError(toErrorState(err));
    }
  }, []);

  // Bootstrap: load demo + matches as required; evaluation loads independently without blocking replay
  const bootstrap = useCallback(async () => {
    cancelAllRequests();
    const controller = new AbortController();
    sessionAbortRef.current = controller;
    setIsBackendWaking(false);

    const wakingTimer = setTimeout(() => {
      if (!controller.signal.aborted) {
        setIsBackendWaking(true);
      }
    }, 2000);

    try {
      let demo: DemoConfigDto | null = null;
      let matchList: MatchSummaryDto[] | null = null;
      const maxAttempts = 2;

      for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
        try {
          const [d, m] = await Promise.all([
            roundLensApi.getDemoConfig(controller.signal, COLD_START_TIMEOUT_MS),
            roundLensApi.getMatches(controller.signal, COLD_START_TIMEOUT_MS),
          ]);
          demo = d;
          matchList = m;
          break;
        } catch (err) {
          if (err instanceof RoundLensApiError && err.isAborted) {
            return;
          }
          const transientWakeError =
            err instanceof RoundLensApiError &&
            err.errorCode !== "CONFIGURATION_ERROR" &&
            (err.isNetworkError || err.status === 502 || err.status === 503 || err.status === 504);

          if (!transientWakeError || attempt >= maxAttempts) {
            throw err;
          }

          setIsBackendWaking(true);
          await new Promise<void>((resolve) => {
            const delayId = setTimeout(resolve, 2000);
            controller.signal.addEventListener(
              "abort",
              () => {
                clearTimeout(delayId);
                resolve();
              },
              { once: true }
            );
          });
          if (controller.signal.aborted) {
            return;
          }
        }
      }

      clearTimeout(wakingTimer);
      setIsBackendWaking(false);
      if (controller.signal.aborted || !demo || !matchList) return;

      void loadEvaluationOptional();

      setDemoConfig(demo);
      setMatches(matchList);

      const defaultSpeed = demo.playback_speeds.includes(4)
        ? 4
        : demo.playback_speeds[0] ?? 1;

      await loadSessionRound({
        matchId: demo.default_match_id,
        mapId: demo.default_map_id,
        roundNumber: demo.default_round_number,
        playbackMode: "ORDINARY",
        autoStart: false,
        speed: defaultSpeed,
        buyPhaseWindowSeconds: demo.buy_phase_window_seconds,
      });
    } catch (err) {
      clearTimeout(wakingTimer);
      setIsBackendWaking(false);
      if (err instanceof RoundLensApiError && err.isAborted) return;
      dispatch({
        type: "SESSION_FAILED",
        error: toErrorState(err),
      });
    }
  }, [cancelAllRequests, loadEvaluationOptional, loadSessionRound]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void bootstrap();
    }, 0);
    return () => {
      clearTimeout(timer);
      cancelAllRequests();
      if (evaluationAbortRef.current) {
        evaluationAbortRef.current.abort();
        evaluationAbortRef.current = null;
      }
    };
  }, [bootstrap, cancelAllRequests]);

  // Active gameplay event scheduler with dedicated playback AbortController (isolated from completion)
  useEffect(() => {
    if (
      state.lifecycle !== "ROUND_ACTIVE" ||
      state.isPaused ||
      state.isBuffering
    ) {
      return;
    }
    const matchId = state.matchId;
    const mapId = state.mapId;
    if (!matchId || !mapId) return;

    const currentGen = state.sessionGeneration;
    const currentEpoch = state.cursorEpoch;
    const currentCursor = state.displayedCursor;
    const total = state.totalCompetitiveEvents;

    if (currentCursor >= total) {
      dispatch({ type: "COMPLETE_ROUND_STREAM", sessionGeneration: currentGen });
      void triggerRoundCompletion({
        sessionGeneration: currentGen,
        matchId,
        mapId,
        roundNumber: state.roundNumber,
        playbackMode: state.playbackMode,
      });
      return;
    }

    const controller = new AbortController();
    playbackAbortRef.current = controller;
    let timerId: ReturnType<typeof setTimeout> | null = null;
    let cancelled = false;

    const runStep = async () => {
      const nextCursor = currentCursor + 1;
      let nextResponse: RoundEventsResponse | null = null;

      if (
        prefetchedNextRef.current &&
        prefetchedNextRef.current.sessionGeneration === currentGen &&
        prefetchedNextRef.current.cursorEpoch === currentEpoch &&
        prefetchedNextRef.current.targetCursor === nextCursor
      ) {
        nextResponse = prefetchedNextRef.current.response;
      } else {
        try {
          nextResponse = await roundLensApi.getRoundEvents(
            matchId,
            mapId,
            state.roundNumber,
            { cursor: nextCursor, afterCursor: currentCursor },
            controller.signal
          );
          if (
            cancelled ||
            sessionGenRef.current !== currentGen ||
            cursorEpochRef.current !== currentEpoch
          ) {
            return;
          }
          prefetchedNextRef.current = {
            sessionGeneration: currentGen,
            cursorEpoch: currentEpoch,
            targetCursor: nextCursor,
            response: nextResponse,
          };
        } catch (err) {
          if (err instanceof RoundLensApiError && err.isAborted) return;
          if (
            sessionGenRef.current !== currentGen ||
            cursorEpochRef.current !== currentEpoch
          ) {
            return;
          }
          dispatch({
            type: "SESSION_FAILED",
            sessionGeneration: currentGen,
            error: toErrorState(err),
          });
          return;
        }
      }

      if (
        cancelled ||
        sessionGenRef.current !== currentGen ||
        cursorEpochRef.current !== currentEpoch
      ) {
        return;
      }

      const prevEvent: ReplayEventDto | null =
        state.events.length > 0 ? state.events[state.events.length - 1] : null;
      const incomingNext: ReplayEventDto | null =
        nextResponse.events.length > 0
          ? nextResponse.events[nextResponse.events.length - 1]
          : null;

      const delayMs = computeNextEventDelayMs({
        prevEvent,
        nextEvent: incomingNext,
        timingMode: nextResponse.timing_mode,
        speed: state.speed,
      });

      timerId = setTimeout(() => {
        if (
          cancelled ||
          sessionGenRef.current !== currentGen ||
          cursorEpochRef.current !== currentEpoch
        ) {
          return;
        }
        prefetchedNextRef.current = null;
        dispatch({
          type: "APPLY_EVENTS_SLICE",
          sessionGeneration: currentGen,
          cursorEpoch: currentEpoch,
          expectedCursor: nextCursor,
          response: nextResponse,
          mode: "APPEND",
        });
      }, delayMs);
    };

    void runStep();

    return () => {
      cancelled = true;
      controller.abort();
      if (playbackAbortRef.current === controller) {
        playbackAbortRef.current = null;
      }
      if (timerId !== null) {
        clearTimeout(timerId);
      }
    };
  }, [
    state.cursorEpoch,
    state.displayedCursor,
    state.events,
    state.isBuffering,
    state.isPaused,
    state.lifecycle,
    state.mapId,
    state.matchId,
    state.playbackMode,
    state.roundNumber,
    state.sessionGeneration,
    state.speed,
    state.totalCompetitiveEvents,
    triggerRoundCompletion,
  ]);

  // Buy-phase reading window timer: wait until explanation resolves (or fails) before ticking down
  useEffect(() => {
    if (state.lifecycle !== "BUY_PHASE" || state.isPaused) {
      return;
    }
    const waitingForInsight =
      state.completedAnalysis?.round_classification === "UPSET" &&
      state.explanation === null &&
      state.explanationError === null;
    if (waitingForInsight) {
      return;
    }

    const intervalId = setInterval(() => {
      dispatch({
        type: "TICK_BUY_PHASE",
        elapsedSeconds: BUY_PHASE_TICK_MS / 1000,
      });
    }, BUY_PHASE_TICK_MS);

    return () => {
      clearInterval(intervalId);
    };
  }, [
    state.completedAnalysis?.round_classification,
    state.explanation,
    state.explanationError,
    state.isPaused,
    state.lifecycle,
  ]);

  // Auto-advance only in ORDINARY mode when buy-phase countdown reaches 0
  useEffect(() => {
    if (
      state.lifecycle === "BUY_PHASE" &&
      state.buyPhaseRemainingSeconds <= 0 &&
      state.playbackMode === "ORDINARY" &&
      state.matchId &&
      state.mapId
    ) {
      const idx = state.orderedRoundNumbers.indexOf(state.roundNumber);
      if (idx >= 0 && idx < state.orderedRoundNumbers.length - 1) {
        const nextNum = state.orderedRoundNumbers[idx + 1];
        const mId = state.matchId;
        const mpId = state.mapId;
        const timer = setTimeout(() => {
          void loadSessionRound({
            matchId: mId,
            mapId: mpId,
            roundNumber: nextNum,
            playbackMode: "ORDINARY",
            autoStart: true,
          });
        }, 0);
        return () => clearTimeout(timer);
      } else {
        const timer = setTimeout(() => {
          dispatch({ type: "FINISH_BUY_PHASE" });
        }, 0);
        return () => clearTimeout(timer);
      }
    }
  }, [
    loadSessionRound,
    state.buyPhaseRemainingSeconds,
    state.lifecycle,
    state.mapId,
    state.matchId,
    state.orderedRoundNumbers,
    state.playbackMode,
    state.roundNumber,
  ]);

  const seekToCursor = useCallback(
    async (cursor: number) => {
      const {
        matchId,
        mapId,
        roundNumber,
        sessionGeneration,
        totalCompetitiveEvents,
        playbackMode,
      } = stateRef.current;
      if (!matchId || !mapId) return;
      const clamped = Math.max(0, Math.min(cursor, totalCompetitiveEvents));

      cancelPlaybackAndSeek();
      if (clamped < totalCompetitiveEvents) {
        cancelCompletion();
      }

      const nextEpoch = cursorEpochRef.current + 1;
      cursorEpochRef.current = nextEpoch;

      const controller = new AbortController();
      playbackAbortRef.current = controller;

      dispatch({
        type: "BEGIN_SEEK",
        sessionGeneration,
        cursorEpoch: nextEpoch,
        targetCursor: clamped,
      });

      try {
        const response = await roundLensApi.getRoundEvents(
          matchId,
          mapId,
          roundNumber,
          { cursor: clamped },
          controller.signal
        );
        if (
          controller.signal.aborted ||
          sessionGenRef.current !== sessionGeneration ||
          cursorEpochRef.current !== nextEpoch
        ) {
          return;
        }
        dispatch({
          type: "APPLY_EVENTS_SLICE",
          sessionGeneration,
          cursorEpoch: nextEpoch,
          expectedCursor: clamped,
          response,
          mode: "REPLACE",
        });

        if (clamped >= response.total_competitive_events) {
          dispatch({
            type: "COMPLETE_ROUND_STREAM",
            sessionGeneration,
          });
          await triggerRoundCompletion({
            sessionGeneration,
            matchId,
            mapId,
            roundNumber,
            playbackMode,
          });
        }
      } catch (err) {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        if (
          sessionGenRef.current !== sessionGeneration ||
          cursorEpochRef.current !== nextEpoch
        ) {
          return;
        }
        dispatch({
          type: "SESSION_FAILED",
          sessionGeneration,
          error: toErrorState(err),
        });
      }
    },
    [cancelCompletion, cancelPlaybackAndSeek, triggerRoundCompletion]
  );

  const startReplay = useCallback(() => {
    if (stateRef.current.lifecycle === "READY") {
      dispatch({ type: "START_PLAYBACK" });
    } else if (stateRef.current.lifecycle === "MATCH_COMPLETE") {
      const { matchId, mapId, orderedRoundNumbers } = stateRef.current;
      if (matchId && mapId) {
        void loadSessionRound({
          matchId,
          mapId,
          roundNumber: orderedRoundNumbers[0],
          playbackMode: "ORDINARY",
          autoStart: true,
        });
      }
    }
  }, [loadSessionRound]);

  const pause = useCallback(() => dispatch({ type: "PAUSE" }), []);
  const resume = useCallback(() => dispatch({ type: "RESUME" }), []);
  const setSpeed = useCallback(
    (speed: number) => dispatch({ type: "SET_SPEED", speed }),
    []
  );

  const restartRound = useCallback(() => {
    const { matchId, mapId, roundNumber } = stateRef.current;
    if (!matchId || !mapId) return;
    void loadSessionRound({
      matchId,
      mapId,
      roundNumber,
      playbackMode: "ORDINARY",
      autoStart: true,
    });
  }, [loadSessionRound]);

  const restartReplay = useCallback(() => {
    const { matchId, mapId, orderedRoundNumbers } = stateRef.current;
    if (!matchId || !mapId) return;
    const firstRound = orderedRoundNumbers[0] ?? navigation?.rounds[0]?.round_number;
    void loadSessionRound({
      matchId,
      mapId,
      roundNumber: firstRound,
      playbackMode: "ORDINARY",
      autoStart: true,
    });
  }, [loadSessionRound, navigation]);

  const previousRound = useCallback(() => {
    const { matchId, mapId, roundNumber, orderedRoundNumbers } = stateRef.current;
    if (!matchId || !mapId) return;
    const idx = orderedRoundNumbers.indexOf(roundNumber);
    if (idx > 0) {
      void loadSessionRound({
        matchId,
        mapId,
        roundNumber: orderedRoundNumbers[idx - 1],
        playbackMode: "ORDINARY",
        autoStart: true,
      });
    }
  }, [loadSessionRound]);

  const nextRound = useCallback(() => {
    const { matchId, mapId, roundNumber, orderedRoundNumbers, lifecycle } =
      stateRef.current;
    if (!matchId || !mapId) return;
    const idx = orderedRoundNumbers.indexOf(roundNumber);
    if (idx >= 0 && idx < orderedRoundNumbers.length - 1) {
      void loadSessionRound({
        matchId,
        mapId,
        roundNumber: orderedRoundNumbers[idx + 1],
        playbackMode: "ORDINARY",
        autoStart: true,
      });
    } else if (lifecycle === "BUY_PHASE" && isLastNavigationRound(stateRef.current)) {
      dispatch({ type: "FINISH_BUY_PHASE" });
    }
  }, [loadSessionRound]);

  const selectRound = useCallback(
    (roundNumber: number, autoStart = true) => {
      const { matchId, mapId } = stateRef.current;
      if (!matchId || !mapId) return;
      void loadSessionRound({
        matchId,
        mapId,
        roundNumber,
        playbackMode: "ORDINARY",
        autoStart,
      });
    },
    [loadSessionRound]
  );

  const selectMatch = useCallback(
    (matchId: string) => {
      const target = matches.find((m) => m.match_id === matchId);
      const mapId = target?.maps[0]?.map_id;
      // Do NOT pass roundNumber=1 so loadSessionRound picks the match's first actual navigation round
      void loadSessionRound({
        matchId,
        mapId,
        playbackMode: "ORDINARY",
        autoStart: false,
      });
    },
    [loadSessionRound, matches]
  );

  const jumpToShowcase = useCallback(
    (item: DemoShowcaseItemDto) => {
      void loadSessionRound({
        matchId: item.match_id,
        mapId: item.map_id,
        roundNumber: item.round_number,
        playbackMode: "DEMO_JUMP",
        autoStart: false,
      });
    },
    [loadSessionRound]
  );

  const retryCurrent = useCallback(() => {
    if (!demoConfig || !stateRef.current.matchId) {
      void bootstrap();
      return;
    }
    void loadSessionRound({
      matchId: stateRef.current.matchId,
      mapId: stateRef.current.mapId ?? undefined,
      roundNumber: stateRef.current.roundNumber,
      playbackMode: stateRef.current.playbackMode,
      autoStart: stateRef.current.playbackMode === "ORDINARY",
    });
  }, [bootstrap, demoConfig, loadSessionRound]);

  const retryExplanation = useCallback(() => {
    const {
      lifecycle,
      sessionGeneration,
      matchId,
      mapId,
      roundNumber,
      playbackMode,
    } = stateRef.current;
    if (!matchId || !mapId) return;
    if (
      lifecycle !== "ROUND_COMPLETE" &&
      lifecycle !== "BUY_PHASE" &&
      lifecycle !== "MATCH_COMPLETE"
    ) {
      return;
    }
    dispatch({ type: "CLEAR_EXPLANATION_ERROR", sessionGeneration });
    if (completionAbortRef.current) {
      completionAbortRef.current.abort();
    }
    const controller = new AbortController();
    completionAbortRef.current = controller;
    void fetchExplanationOnly({
      sessionGeneration,
      matchId,
      mapId,
      roundNumber,
      playbackMode,
      signal: controller.signal,
    });
  }, [fetchExplanationOnly]);

  const activeRoundKey =
    state.matchId && state.mapId
      ? `${state.matchId}::${state.mapId}::${state.roundNumber}`
      : null;

  const regenerateExplanation = useCallback(() => {
    const {
      lifecycle,
      sessionGeneration,
      matchId,
      mapId,
      roundNumber,
      playbackMode,
      completedAnalysis,
    } = stateRef.current;
    if (!matchId || !mapId) return;
    if (
      lifecycle !== "ROUND_COMPLETE" &&
      lifecycle !== "BUY_PHASE" &&
      lifecycle !== "MATCH_COMPLETE"
    ) {
      return;
    }
    if (
      completedAnalysis?.round_classification !== "UPSET" ||
      completedAnalysis?.insight_quality === "OUTCOME_ONLY" ||
      completedAnalysis?.insight_quality === "INSUFFICIENT_DATA"
    ) {
      return;
    }
    const rKey = `${matchId}::${mapId}::${roundNumber}`;
    if (freshLoadingKey === rKey) return;

    cancelFreshGeneration();
    const controller = new AbortController();
    freshAbortRef.current = controller;
    setFreshLoadingKey(rKey);
    setFreshByRound((prev) => ({
      ...prev,
      [rKey]: { response: prev[rKey]?.response ?? null, errorMessage: null },
    }));

    const expCtx = playbackMode === "DEMO_JUMP" ? "DEMO_JUMP" : "BUY_PHASE";
    void roundLensApi
      .regenerateRoundExplanation(
        { matchId, mapId, roundNumber, playbackContext: expCtx },
        controller.signal
      )
      .then((res) => {
        if (controller.signal.aborted || sessionGenRef.current !== sessionGeneration) {
          return;
        }
        setFreshLoadingKey(null);
        if (res.fresh_status === "FRESH_AI_EXPLANATION" && res.explanation) {
          dispatch({
            type: "APPLY_EXPLANATION",
            sessionGeneration,
            explanation: res.explanation,
          });
          setFreshByRound((prev) => ({
            ...prev,
            [rKey]: { response: res, errorMessage: null },
          }));
        } else {
          setFreshByRound((prev) => ({
            ...prev,
            [rKey]: { response: res, errorMessage: res.message },
          }));
        }
      })
      .catch((err: unknown) => {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        if (sessionGenRef.current !== sessionGeneration) return;
        setFreshLoadingKey(null);
        const msg =
          err instanceof RoundLensApiError
            ? err.message
            : "Unable to generate a fresh insight right now; retained existing insight.";
        setFreshByRound((prev) => ({
          ...prev,
          [rKey]: { response: prev[rKey]?.response ?? null, errorMessage: msg },
        }));
      });
  }, [cancelFreshGeneration, freshLoadingKey]);

  const retryEvaluation = useCallback(() => {
    void loadEvaluationOptional();
  }, [loadEvaluationOptional]);

  const setEvidenceOpen = useCallback(
    (open: boolean) => dispatch({ type: "SET_EVIDENCE_OPEN", open }),
    []
  );

  const highlightEvent = useCallback(
    (eventId: string | null) => dispatch({ type: "HIGHLIGHT_EVENT", eventId }),
    []
  );

  const freshGeneration: FreshGenerationUiState = activeRoundKey
    ? {
        isGenerating: freshLoadingKey === activeRoundKey,
        response: freshByRound[activeRoundKey]?.response ?? null,
        errorMessage: freshByRound[activeRoundKey]?.errorMessage ?? null,
      }
    : { isGenerating: false, response: null, errorMessage: null };

  return {
    demoConfig,
    matches,
    matchDetail,
    navigation,
    evaluation,
    evaluationError,
    isBackendWaking,
    state,
    freshGeneration,
    startReplay,
    pause,
    resume,
    setSpeed,
    seekToCursor,
    restartRound,
    restartReplay,
    previousRound,
    nextRound,
    selectRound,
    selectMatch,
    jumpToShowcase,
    retryCurrent,
    retryExplanation,
    regenerateExplanation,
    retryEvaluation,
    setEvidenceOpen,
    highlightEvent,
  };
}
