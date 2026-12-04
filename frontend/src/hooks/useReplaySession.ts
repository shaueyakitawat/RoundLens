"use client";

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { RoundLensApiError, roundLensApi } from "@/lib/api/client";
import {
  createInitialReplayState,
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

export interface UseReplaySessionResult {
  demoConfig: DemoConfigDto | null;
  matches: MatchSummaryDto[];
  matchDetail: MatchDetailDto | null;
  navigation: RoundNavigationResponse | null;
  evaluation: EvaluationStatusDto | null;
  state: ReplayMachineState;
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

  const [state, dispatch] = useReducer(replayReducer, undefined, () =>
    createInitialReplayState(4, 30)
  );

  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  const sessionGenRef = useRef(state.sessionGeneration);
  const activeRequestAbortRef = useRef<AbortController | null>(null);
  const matchCacheRef = useRef<
    Map<string, { detail: MatchDetailDto; nav: RoundNavigationResponse }>
  >(new Map());
  const prefetchedNextRef = useRef<{
    sessionGeneration: number;
    targetCursor: number;
    response: RoundEventsResponse;
  } | null>(null);

  const cancelPendingRequests = useCallback(() => {
    if (activeRequestAbortRef.current) {
      activeRequestAbortRef.current.abort();
      activeRequestAbortRef.current = null;
    }
    prefetchedNextRef.current = null;
  }, []);

  const fetchCompletedAndExplanation = useCallback(
    async (params: {
      sessionGeneration: number;
      matchId: string;
      mapId: string;
      roundNumber: number;
      playbackMode: ReplayPlaybackMode;
      signal: AbortSignal;
    }) => {
      const ctx = params.playbackMode === "DEMO_JUMP" ? "DEMO_JUMP" : "ROUND_COMPLETE";
      const analysis = await roundLensApi.getRoundAnalysis(
        params.matchId,
        params.mapId,
        params.roundNumber,
        ctx,
        params.signal
      );
      if (
        params.signal.aborted ||
        stateRef.current.sessionGeneration !== params.sessionGeneration
      ) {
        return;
      }
      dispatch({
        type: "APPLY_COMPLETED_OUTCOME",
        sessionGeneration: params.sessionGeneration,
        analysis,
        enterBuyPhase: true,
      });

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
          stateRef.current.sessionGeneration !== params.sessionGeneration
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
        if (stateRef.current.sessionGeneration !== params.sessionGeneration) return;
        dispatch({
          type: "EXPLANATION_FAILED",
          sessionGeneration: params.sessionGeneration,
          error: toErrorState(err),
        });
      }
    },
    []
  );

  const loadSessionRound = useCallback(
    async (params: {
      matchId: string;
      mapId?: string;
      roundNumber: number;
      playbackMode?: ReplayPlaybackMode;
      autoStart?: boolean;
      speed?: number;
      buyPhaseWindowSeconds?: number;
    }) => {
      cancelPendingRequests();
      const controller = new AbortController();
      activeRequestAbortRef.current = controller;

      const nextGen = sessionGenRef.current + 1;
      sessionGenRef.current = nextGen;
      const mode = params.playbackMode ?? "ORDINARY";

      dispatch({
        type: "BEGIN_SESSION",
        matchId: params.matchId,
        mapId: params.mapId ?? stateRef.current.mapId ?? "",
        roundNumber: params.roundNumber,
        totalRounds: stateRef.current.totalRounds,
        playbackMode: mode,
        speed: params.speed,
        buyPhaseWindowSeconds: params.buyPhaseWindowSeconds,
      });

      try {
        let cached = matchCacheRef.current.get(params.matchId);
        if (!cached) {
          const detail = await roundLensApi.getMatchDetail(params.matchId, controller.signal);
          const resolvedMapId = params.mapId ?? detail.maps[0]?.map_id;
          if (!resolvedMapId) {
            throw new RoundLensApiError({
              status: 404,
              errorCode: "UNKNOWN_MAP",
              message: `No map registered for match ${params.matchId}.`,
            });
          }
          const nav = await roundLensApi.getRoundNavigation(
            params.matchId,
            resolvedMapId,
            controller.signal
          );
          cached = { detail, nav };
          matchCacheRef.current.set(params.matchId, cached);
        }

        if (controller.signal.aborted || stateRef.current.sessionGeneration !== nextGen) {
          return;
        }

        const resolvedMapId = params.mapId ?? cached.detail.maps[0].map_id;
        setMatchDetail(cached.detail);
        setNavigation(cached.nav);

        if (controller.signal.aborted || sessionGenRef.current !== nextGen) {
          return;
        }

        const [roundStart, initialEvents] = await Promise.all([
          roundLensApi.getRoundStartState(
            params.matchId,
            resolvedMapId,
            params.roundNumber,
            controller.signal
          ),
          roundLensApi.getRoundEvents(
            params.matchId,
            resolvedMapId,
            params.roundNumber,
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
                  params.roundNumber,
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
            roundStart,
            initialEvents: fullEvents,
            autoStart: false,
          });

          await fetchCompletedAndExplanation({
            sessionGeneration: nextGen,
            matchId: params.matchId,
            mapId: resolvedMapId,
            roundNumber: params.roundNumber,
            playbackMode: "DEMO_JUMP",
            signal: controller.signal,
          });
          return;
        }

        dispatch({
          type: "ROUND_LOADED",
          sessionGeneration: nextGen,
          roundStart,
          initialEvents,
          autoStart: params.autoStart ?? false,
        });
      } catch (err) {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        dispatch({
          type: "SESSION_FAILED",
          sessionGeneration: nextGen,
          error: toErrorState(err),
        });
      }
    },
    [cancelPendingRequests, fetchCompletedAndExplanation]
  );

  // Initial bootstrap: GET /api/v1/demo, /api/v1/matches, /api/v1/evaluation
  const bootstrap = useCallback(async () => {
    cancelPendingRequests();
    const controller = new AbortController();
    activeRequestAbortRef.current = controller;

    try {
      const [demo, matchList, evalStatus] = await Promise.all([
        roundLensApi.getDemoConfig(controller.signal),
        roundLensApi.getMatches(controller.signal),
        roundLensApi.getEvaluationStatus(controller.signal),
      ]);
      if (controller.signal.aborted) return;

      setDemoConfig(demo);
      setMatches(matchList);
      setEvaluation(evalStatus);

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
      if (err instanceof RoundLensApiError && err.isAborted) return;
      dispatch({
        type: "SESSION_FAILED",
        error: toErrorState(err),
      });
    }
  }, [cancelPendingRequests, loadSessionRound]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void bootstrap();
    }, 0);
    return () => {
      clearTimeout(timer);
      cancelPendingRequests();
    };
  }, [bootstrap, cancelPendingRequests]);

  // Active gameplay event scheduler with single-step bounded incremental lookahead
  useEffect(() => {
    if (state.lifecycle !== "ROUND_ACTIVE" || state.isPaused) {
      return;
    }
    const matchId = state.matchId;
    const mapId = state.mapId;
    if (!matchId || !mapId) return;

    const currentGen = state.sessionGeneration;
    const currentCursor = state.displayedCursor;
    const total = state.totalCompetitiveEvents;

    const controller = new AbortController();
    let timerId: ReturnType<typeof setTimeout> | null = null;
    let cancelled = false;

    const runStep = async () => {
      if (currentCursor >= total) {
        dispatch({ type: "COMPLETE_ROUND_STREAM", sessionGeneration: currentGen });
        try {
          await fetchCompletedAndExplanation({
            sessionGeneration: currentGen,
            matchId,
            mapId,
            roundNumber: state.roundNumber,
            playbackMode: state.playbackMode,
            signal: controller.signal,
          });
        } catch (err) {
          if (err instanceof RoundLensApiError && err.isAborted) return;
          dispatch({
            type: "SESSION_FAILED",
            sessionGeneration: currentGen,
            error: toErrorState(err),
          });
        }
        return;
      }

      const nextCursor = currentCursor + 1;
      let nextResponse: RoundEventsResponse | null = null;

      if (
        prefetchedNextRef.current &&
        prefetchedNextRef.current.sessionGeneration === currentGen &&
        prefetchedNextRef.current.targetCursor === nextCursor
      ) {
        nextResponse = prefetchedNextRef.current.response;
      } else {
        dispatch({
          type: "SET_BUFFERING",
          sessionGeneration: currentGen,
          isBuffering: true,
        });
        try {
          nextResponse = await roundLensApi.getRoundEvents(
            matchId,
            mapId,
            state.roundNumber,
            { cursor: nextCursor, afterCursor: currentCursor },
            controller.signal
          );
          if (cancelled || stateRef.current.sessionGeneration !== currentGen) return;
          prefetchedNextRef.current = {
            sessionGeneration: currentGen,
            targetCursor: nextCursor,
            response: nextResponse,
          };
        } catch (err) {
          if (err instanceof RoundLensApiError && err.isAborted) return;
          dispatch({
            type: "SESSION_FAILED",
            sessionGeneration: currentGen,
            error: toErrorState(err),
          });
          return;
        }
      }

      if (cancelled || stateRef.current.sessionGeneration !== currentGen) return;
      dispatch({
        type: "SET_BUFFERING",
        sessionGeneration: currentGen,
        isBuffering: false,
      });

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
        if (cancelled || stateRef.current.sessionGeneration !== currentGen) return;
        prefetchedNextRef.current = null;
        dispatch({
          type: "APPLY_EVENTS_SLICE",
          sessionGeneration: currentGen,
          response: nextResponse,
          mode: "APPEND",
        });
      }, delayMs);
    };

    void runStep();

    return () => {
      cancelled = true;
      controller.abort();
      if (timerId !== null) {
        clearTimeout(timerId);
      }
    };
  }, [
    fetchCompletedAndExplanation,
    state.displayedCursor,
    state.events,
    state.isPaused,
    state.lifecycle,
    state.mapId,
    state.matchId,
    state.playbackMode,
    state.roundNumber,
    state.sessionGeneration,
    state.speed,
    state.totalCompetitiveEvents,
  ]);

  // Buy-phase reading window timer (auto-advances in ORDINARY mode, holds on DEMO_JUMP)
  useEffect(() => {
    if (state.lifecycle !== "BUY_PHASE" || state.isPaused) {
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
  }, [state.isPaused, state.lifecycle]);

  useEffect(() => {
    if (
      state.lifecycle === "BUY_PHASE" &&
      state.buyPhaseRemainingSeconds <= 0 &&
      state.playbackMode === "ORDINARY" &&
      state.matchId &&
      state.mapId
    ) {
      if (state.roundNumber < state.totalRounds) {
        void loadSessionRound({
          matchId: state.matchId,
          mapId: state.mapId,
          roundNumber: state.roundNumber + 1,
          playbackMode: "ORDINARY",
          autoStart: true,
        });
      } else {
        dispatch({ type: "FINISH_BUY_PHASE" });
      }
    }
  }, [
    loadSessionRound,
    state.buyPhaseRemainingSeconds,
    state.lifecycle,
    state.mapId,
    state.matchId,
    state.playbackMode,
    state.roundNumber,
    state.totalRounds,
  ]);

  const seekToCursor = useCallback(
    async (cursor: number) => {
      const { matchId, mapId, roundNumber, sessionGeneration, totalCompetitiveEvents } =
        stateRef.current;
      if (!matchId || !mapId) return;
      const clamped = Math.max(0, Math.min(cursor, totalCompetitiveEvents));
      cancelPendingRequests();
      const controller = new AbortController();
      activeRequestAbortRef.current = controller;

      dispatch({
        type: "SET_BUFFERING",
        sessionGeneration,
        isBuffering: true,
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
          stateRef.current.sessionGeneration !== sessionGeneration
        ) {
          return;
        }
        dispatch({
          type: "APPLY_EVENTS_SLICE",
          sessionGeneration,
          response,
          mode: "REPLACE",
        });

        if (clamped >= response.total_competitive_events) {
          dispatch({
            type: "COMPLETE_ROUND_STREAM",
            sessionGeneration,
          });
          await fetchCompletedAndExplanation({
            sessionGeneration,
            matchId,
            mapId,
            roundNumber,
            playbackMode: stateRef.current.playbackMode,
            signal: controller.signal,
          });
        }
      } catch (err) {
        if (err instanceof RoundLensApiError && err.isAborted) return;
        dispatch({
          type: "SESSION_FAILED",
          sessionGeneration,
          error: toErrorState(err),
        });
      }
    },
    [cancelPendingRequests, fetchCompletedAndExplanation]
  );

  const startReplay = useCallback(() => {
    if (stateRef.current.lifecycle === "READY") {
      dispatch({ type: "START_PLAYBACK" });
    } else if (stateRef.current.lifecycle === "MATCH_COMPLETE") {
      const { matchId, mapId } = stateRef.current;
      if (matchId && mapId) {
        void loadSessionRound({
          matchId,
          mapId,
          roundNumber: 1,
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
    const { matchId, mapId } = stateRef.current;
    if (!matchId || !mapId) return;
    const firstRound = navigation?.rounds[0]?.round_number ?? 1;
    void loadSessionRound({
      matchId,
      mapId,
      roundNumber: firstRound,
      playbackMode: "ORDINARY",
      autoStart: true,
    });
  }, [loadSessionRound, navigation]);

  const previousRound = useCallback(() => {
    const { matchId, mapId, roundNumber } = stateRef.current;
    if (!matchId || !mapId || !navigation) return;
    const idx = navigation.rounds.findIndex((r) => r.round_number === roundNumber);
    if (idx > 0) {
      void loadSessionRound({
        matchId,
        mapId,
        roundNumber: navigation.rounds[idx - 1].round_number,
        playbackMode: "ORDINARY",
        autoStart: true,
      });
    }
  }, [loadSessionRound, navigation]);

  const nextRound = useCallback(() => {
    const { matchId, mapId, roundNumber } = stateRef.current;
    if (!matchId || !mapId || !navigation) return;
    const idx = navigation.rounds.findIndex((r) => r.round_number === roundNumber);
    if (idx >= 0 && idx < navigation.rounds.length - 1) {
      void loadSessionRound({
        matchId,
        mapId,
        roundNumber: navigation.rounds[idx + 1].round_number,
        playbackMode: "ORDINARY",
        autoStart: true,
      });
    } else if (stateRef.current.lifecycle === "BUY_PHASE") {
      dispatch({ type: "FINISH_BUY_PHASE" });
    }
  }, [loadSessionRound, navigation]);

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
      void loadSessionRound({
        matchId,
        mapId,
        roundNumber: 1,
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

  const retryEvaluation = useCallback(() => {
    void roundLensApi
      .getEvaluationStatus()
      .then((ev) => setEvaluation(ev))
      .catch(() => undefined);
  }, []);

  const setEvidenceOpen = useCallback(
    (open: boolean) => dispatch({ type: "SET_EVIDENCE_OPEN", open }),
    []
  );

  const highlightEvent = useCallback(
    (eventId: string | null) => dispatch({ type: "HIGHLIGHT_EVENT", eventId }),
    []
  );

  return {
    demoConfig,
    matches,
    matchDetail,
    navigation,
    evaluation,
    state: {
      ...state,
      totalRounds: navigation?.rounds.length ?? state.totalRounds,
    },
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
    retryEvaluation,
    setEvidenceOpen,
    highlightEvent,
  };
}
