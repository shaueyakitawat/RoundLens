"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { COLD_START_TIMEOUT_MS, RoundLensApiError, roundLensApi } from "@/lib/api/client";
import type { ReplayErrorState } from "@/lib/replay/stateMachine";
import type {
  RoundReviewMapDetailDto,
  RoundReviewMatchSummaryDto,
  RoundReviewRoundDto,
} from "@/types/api";

export type RoundReviewFilter = "all" | "key" | "combined" | "clutch" | "economy";
export type RoundReviewLoadStatus = "loading" | "ready" | "empty" | "error";

export function matchesReviewFilter(
  rnd: RoundReviewRoundDto,
  filter: RoundReviewFilter
): boolean {
  if (filter === "all") return true;
  if (!isQualifyingKeyReviewRound(rnd)) return false;
  if (filter === "key") return true;
  const trigs = [rnd.primary_trigger, ...rnd.additional_triggers].filter(Boolean);
  if (filter === "combined") {
    return trigs.includes("CLUTCH") && trigs.includes("ECONOMY_UPSET");
  }
  if (filter === "clutch") return trigs.includes("CLUTCH");
  if (filter === "economy") return trigs.includes("ECONOMY_UPSET");
  return true;
}

export interface UseRoundReviewResult {
  status: RoundReviewLoadStatus;
  matches: RoundReviewMatchSummaryDto[];
  selectedMatchId: string | null;
  selectedMapId: string | null;
  mapDetail: RoundReviewMapDetailDto | null;
  selectedRound: RoundReviewRoundDto | null;
  selectedRoundNumber: number;
  roundFilter: RoundReviewFilter;
  visibleRounds: RoundReviewRoundDto[];
  isEvidenceOpen: boolean;
  isConnectingSlow?: boolean;
  error: ReplayErrorState | null;
  selectMatch: (matchId: string, mapId?: string, roundNumber?: number) => void;
  selectRound: (roundNumber: number) => void;
  previousRound: () => void;
  nextRound: () => void;
  setRoundFilter: (filter: RoundReviewFilter) => void;
  setEvidenceOpen: (open: boolean) => void;
  retry: () => void;
}

function toReviewError(err: unknown): ReplayErrorState {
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
    message: err instanceof Error ? err.message : "Failed to load professional round review.",
    requestId: null,
    status: 0,
  };
}

export function isQualifyingKeyReviewRound(rnd: RoundReviewRoundDto): boolean {
  return (
    rnd.round_classification === "UPSET" &&
    rnd.primary_trigger !== null &&
    rnd.primary_trigger !== undefined
  );
}

export function useRoundReview(): UseRoundReviewResult {
  const [status, setStatus] = useState<RoundReviewLoadStatus>("loading");
  const [matches, setMatches] = useState<RoundReviewMatchSummaryDto[]>([]);
  const [selectedMatchId, setSelectedMatchId] = useState<string | null>(null);
  const [selectedMapId, setSelectedMapId] = useState<string | null>(null);
  const [mapDetail, setMapDetail] = useState<RoundReviewMapDetailDto | null>(null);
  const [selectedRoundNumber, setSelectedRoundNumber] = useState<number>(1);
  const [roundFilter, setRoundFilter] = useState<RoundReviewFilter>("all");
  const [isEvidenceOpen, setEvidenceOpen] = useState<boolean>(false);
  const [isConnectingSlow, setIsConnectingSlow] = useState<boolean>(false);
  const [error, setError] = useState<ReplayErrorState | null>(null);

  const requestGenRef = useRef<number>(0);
  const abortRef = useRef<AbortController | null>(null);
  const detailCacheRef = useRef<Map<string, RoundReviewMapDetailDto>>(new Map());

  const cancelPending = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  }, []);

  const loadMapDetail = useCallback(
    async (params: {
      matchId: string;
      mapId: string;
      roundNumber?: number;
      gen: number;
      signal: AbortSignal;
    }) => {
      const cacheKey = `${params.matchId}::${params.mapId}`;
      const cached = detailCacheRef.current.get(cacheKey);
      let detail: RoundReviewMapDetailDto;
      if (cached) {
        detail = cached;
      } else {
        detail = await roundLensApi.getRoundReviewMapDetail(
          params.matchId,
          params.mapId,
          params.signal,
          COLD_START_TIMEOUT_MS
        );
        if (params.signal.aborted || requestGenRef.current !== params.gen) {
          return;
        }
        detailCacheRef.current.set(cacheKey, detail);
      }

      if (params.signal.aborted || requestGenRef.current !== params.gen) {
        return;
      }

      setMapDetail(detail);
      setSelectedMatchId(detail.match_id);
      setSelectedMapId(detail.map_id);
      setError(null);
      setStatus("ready");

      const ordered = detail.rounds.map((r) => r.round_number);
      const featuredFromMeta =
        typeof detail.featured_round_number === "number" &&
        ordered.includes(detail.featured_round_number)
          ? detail.featured_round_number
          : undefined;
      const firstKeyRound = detail.rounds.find(isQualifyingKeyReviewRound)?.round_number;
      const targetRound =
        params.roundNumber !== undefined && ordered.includes(params.roundNumber)
          ? params.roundNumber
          : featuredFromMeta ?? firstKeyRound ?? ordered[0] ?? 1;
      setSelectedRoundNumber(targetRound);
      setEvidenceOpen(false);
    },
    []
  );

  const fetchInitialReview = useCallback(async () => {
    cancelPending();
    const controller = new AbortController();
    abortRef.current = controller;
    const gen = ++requestGenRef.current;

    const slowTimer = setTimeout(() => {
      if (!controller.signal.aborted && requestGenRef.current === gen) {
        setIsConnectingSlow(true);
      }
    }, 2000);

    try {
      let list: RoundReviewMatchSummaryDto[] | null = null;
      const maxAttempts = 2;
      for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
        try {
          list = await roundLensApi.getRoundReviewMatches(
            controller.signal,
            COLD_START_TIMEOUT_MS
          );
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
          await new Promise<void>((resolve) => {
            const t = setTimeout(resolve, 1200);
            controller.signal.addEventListener(
              "abort",
              () => {
                clearTimeout(t);
                resolve();
              },
              { once: true }
            );
          });
          if (controller.signal.aborted || requestGenRef.current !== gen) {
            return;
          }
        }
      }
      if (!list || controller.signal.aborted || requestGenRef.current !== gen) {
        return;
      }
      setMatches(list);
      if (list.length === 0) {
        setMapDetail(null);
        setSelectedMatchId(null);
        setSelectedMapId(null);
        setStatus("empty");
        setIsConnectingSlow(false);
        return;
      }

      const first = list[0];
      const firstMapId = first.maps[0]?.map_id;
      if (!firstMapId) {
        setStatus("empty");
        setIsConnectingSlow(false);
        return;
      }

      await loadMapDetail({
        matchId: first.match_id,
        mapId: firstMapId,
        gen,
        signal: controller.signal,
      });
      setIsConnectingSlow(false);
    } catch (err) {
      if (err instanceof RoundLensApiError && err.isAborted) {
        return;
      }
      if (requestGenRef.current !== gen) {
        return;
      }
      setIsConnectingSlow(false);
      setError(toReviewError(err));
      setStatus("error");
    } finally {
      clearTimeout(slowTimer);
    }
  }, [cancelPending, loadMapDetail]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void fetchInitialReview();
    }, 0);
    return () => {
      clearTimeout(timer);
      cancelPending();
    };
  }, [cancelPending, fetchInitialReview]);

  const selectMatch = useCallback(
    (matchId: string, mapId?: string, roundNumber?: number) => {
      cancelPending();
      const controller = new AbortController();
      abortRef.current = controller;
      const gen = ++requestGenRef.current;

      const summary = matches.find((m) => m.match_id === matchId);
      const resolvedMapId = mapId ?? summary?.maps[0]?.map_id;
      if (!resolvedMapId) {
        return;
      }

      if (roundNumber !== undefined) {
        setRoundFilter("all");
      }
      setStatus("loading");
      setError(null);

      void loadMapDetail({
        matchId,
        mapId: resolvedMapId,
        roundNumber,
        gen,
        signal: controller.signal,
      }).catch((err: unknown) => {
        if (err instanceof RoundLensApiError && err.isAborted) {
          return;
        }
        if (requestGenRef.current !== gen) {
          return;
        }
        setError(toReviewError(err));
        setStatus("error");
      });
    },
    [cancelPending, loadMapDetail, matches]
  );

  const selectRound = useCallback((roundNumber: number) => {
    setSelectedRoundNumber(roundNumber);
    setEvidenceOpen(false);
  }, []);

  const visibleRounds = useMemo(() => {
    const all = mapDetail?.rounds ?? [];
    return all.filter((r) => matchesReviewFilter(r, roundFilter));
  }, [mapDetail?.rounds, roundFilter]);

  const selectedRound = useMemo(() => {
    const all = mapDetail?.rounds ?? [];
    return all.find((r) => r.round_number === selectedRoundNumber) ?? all[0] ?? null;
  }, [mapDetail?.rounds, selectedRoundNumber]);

  const handleSetRoundFilter = useCallback(
    (nextFilter: RoundReviewFilter) => {
      setRoundFilter(nextFilter);
      if (nextFilter !== "all") {
        const filtered = (mapDetail?.rounds ?? []).filter((r) =>
          matchesReviewFilter(r, nextFilter)
        );
        if (filtered.length > 0 && !filtered.some((r) => r.round_number === selectedRoundNumber)) {
          setSelectedRoundNumber(filtered[0].round_number);
          setEvidenceOpen(false);
        }
      }
    },
    [mapDetail?.rounds, selectedRoundNumber]
  );

  const previousRound = useCallback(() => {
    const pool = visibleRounds.length > 0 ? visibleRounds : (mapDetail?.rounds ?? []);
    const idx = pool.findIndex((r) => r.round_number === selectedRoundNumber);
    if (idx > 0) {
      setSelectedRoundNumber(pool[idx - 1].round_number);
      setEvidenceOpen(false);
    }
  }, [mapDetail?.rounds, selectedRoundNumber, visibleRounds]);

  const nextRound = useCallback(() => {
    const pool = visibleRounds.length > 0 ? visibleRounds : (mapDetail?.rounds ?? []);
    const idx = pool.findIndex((r) => r.round_number === selectedRoundNumber);
    if (idx >= 0 && idx < pool.length - 1) {
      setSelectedRoundNumber(pool[idx + 1].round_number);
      setEvidenceOpen(false);
    }
  }, [mapDetail?.rounds, selectedRoundNumber, visibleRounds]);

  const retry = useCallback(() => {
    if (selectedMatchId && selectedMapId) {
      selectMatch(selectedMatchId, selectedMapId, selectedRoundNumber);
    } else {
      setStatus("loading");
      setError(null);
      void fetchInitialReview();
    }
  }, [fetchInitialReview, selectMatch, selectedMapId, selectedMatchId, selectedRoundNumber]);

  return {
    status,
    matches,
    selectedMatchId,
    selectedMapId,
    mapDetail,
    selectedRound,
    selectedRoundNumber,
    roundFilter,
    visibleRounds,
    isEvidenceOpen,
    isConnectingSlow,
    error,
    selectMatch,
    selectRound,
    previousRound,
    nextRound,
    setRoundFilter: handleSetRoundFilter,
    setEvidenceOpen,
    retry,
  };
}
