import type {
  ApiErrorResponse,
  CompletedRoundAnalysisDto,
  DemoConfigDto,
  EvaluationStatusDto,
  ExplanationDeliverableDto,
  FreshRegenerateResponseDto,
  GridDiscoveryResponseDto,
  HealthResponse,
  IntegrationStatusResponseDto,
  MatchDetailDto,
  MatchSummaryDto,
  PlaybackContext,
  RoundEventsResponse,
  RoundNavigationResponse,
  RoundReviewMapDetailDto,
  RoundReviewMatchSummaryDto,
  RoundStartStateDto,
} from "@/types/api";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const DEFAULT_TIMEOUT_MS = 10000;
export const COLD_START_TIMEOUT_MS = 35000;

export class RoundLensApiError extends Error {
  readonly status: number;
  readonly errorCode: string;
  readonly requestId: string | null;
  readonly isNetworkError: boolean;
  readonly isAborted: boolean;

  constructor(params: {
    message: string;
    status?: number;
    errorCode?: string;
    requestId?: string | null;
    isNetworkError?: boolean;
    isAborted?: boolean;
  }) {
    super(params.message);
    this.name = "RoundLensApiError";
    this.status = params.status ?? 0;
    this.errorCode = params.errorCode ?? "UNEXPECTED_ERROR";
    this.requestId = params.requestId ?? null;
    this.isNetworkError = params.isNetworkError ?? false;
    this.isAborted = params.isAborted ?? false;
  }
}

function isLocalHostname(hostname: string): boolean {
  return hostname === "localhost" || hostname === "127.0.0.1" || hostname === "::1";
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const isBrowser = typeof window !== "undefined";
  const browserHost = isBrowser ? window.location.hostname : "localhost";
  const browserIsRemote = isBrowser && !isLocalHostname(browserHost);
  const browserIsHttps = isBrowser && window.location.protocol === "https:";

  if (!configured || configured.length === 0) {
    if (browserIsRemote) {
      throw new RoundLensApiError({
        status: 0,
        errorCode: "CONFIGURATION_ERROR",
        message:
          "NEXT_PUBLIC_API_BASE_URL is not configured for this deployed origin.",
      });
    }
    return DEFAULT_API_BASE_URL;
  }

  const normalized = configured.replace(/\/+$/, "");
  try {
    const parsed = new URL(normalized);
    if (browserIsRemote && isLocalHostname(parsed.hostname)) {
      throw new RoundLensApiError({
        status: 0,
        errorCode: "CONFIGURATION_ERROR",
        message:
          "Deployed frontend cannot target localhost or 127.0.0.1 as backend API URL.",
      });
    }
    if (browserIsHttps && parsed.protocol !== "https:" && !isLocalHostname(parsed.hostname)) {
      throw new RoundLensApiError({
        status: 0,
        errorCode: "CONFIGURATION_ERROR",
        message: "Deployed HTTPS frontend requires an HTTPS backend API URL.",
      });
    }
  } catch (err) {
    if (err instanceof RoundLensApiError) {
      throw err;
    }
    throw new RoundLensApiError({
      status: 0,
      errorCode: "CONFIGURATION_ERROR",
      message: "NEXT_PUBLIC_API_BASE_URL is not a valid URL.",
    });
  }

  return normalized;
}

function isAbortError(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === "AbortError") ||
    (err instanceof Error && err.name === "AbortError")
  );
}

async function requestJson<T>(
  path: string,
  options: {
    method?: "GET" | "POST";
    body?: unknown;
    signal?: AbortSignal;
    timeoutMs?: number;
  } = {}
): Promise<T> {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const controller = new AbortController();
  let timedOut = false;

  const onCallerAbort = () => {
    controller.abort();
  };
  if (options.signal) {
    if (options.signal.aborted) {
      controller.abort();
    } else {
      options.signal.addEventListener("abort", onCallerAbort, { once: true });
    }
  }

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      method: options.method ?? "GET",
      headers:
        options.body !== undefined
          ? { "Content-Type": "application/json", Accept: "application/json" }
          : { Accept: "application/json" },
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
      cache: "no-store",
    });

    if (!response.ok) {
      let parsed: ApiErrorResponse | null = null;
      try {
        const raw: unknown = await response.json();
        if (
          raw &&
          typeof raw === "object" &&
          "error_code" in raw &&
          "message" in raw
        ) {
          parsed = raw as ApiErrorResponse;
        }
      } catch {
        parsed = null;
      }

      throw new RoundLensApiError({
        status: response.status,
        errorCode:
          parsed?.error_code ??
          (response.status === 429 ? "RATE_LIMITED" : `HTTP_${response.status}`),
        message:
          parsed?.message ??
          `Server responded with HTTP ${response.status} for ${path}.`,
        requestId:
          parsed?.request_id ?? response.headers.get("x-request-id"),
      });
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof RoundLensApiError) {
      throw err;
    }
    if (isAbortError(err)) {
      if (timedOut) {
        throw new RoundLensApiError({
          status: 504,
          errorCode: "REQUEST_TIMEOUT",
          message: "Request timed out while waiting for the RoundLens backend.",
          isNetworkError: true,
        });
      }
      throw new RoundLensApiError({
        status: 0,
        errorCode: "REQUEST_ABORTED",
        message: "Request cancelled.",
        isAborted: true,
      });
    }
    throw new RoundLensApiError({
      status: 0,
      errorCode: "BACKEND_UNAVAILABLE",
      message:
        err instanceof Error
          ? err.message
          : "Unable to reach the RoundLens backend service.",
      isNetworkError: true,
    });
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", onCallerAbort);
  }
}

export const roundLensApi = {
  getHealth(signal?: AbortSignal, timeoutMs?: number): Promise<HealthResponse> {
    return requestJson<HealthResponse>("/health", { signal, timeoutMs });
  },

  getDemoConfig(signal?: AbortSignal, timeoutMs?: number): Promise<DemoConfigDto> {
    return requestJson<DemoConfigDto>("/api/v1/demo", { signal, timeoutMs });
  },

  getMatches(signal?: AbortSignal, timeoutMs?: number): Promise<MatchSummaryDto[]> {
    return requestJson<MatchSummaryDto[]>("/api/v1/matches", { signal, timeoutMs });
  },

  getMatchDetail(matchId: string, signal?: AbortSignal): Promise<MatchDetailDto> {
    return requestJson<MatchDetailDto>(
      `/api/v1/matches/${encodeURIComponent(matchId)}`,
      { signal }
    );
  },

  getRoundNavigation(
    matchId: string,
    mapId: string,
    signal?: AbortSignal
  ): Promise<RoundNavigationResponse> {
    return requestJson<RoundNavigationResponse>(
      `/api/v1/matches/${encodeURIComponent(matchId)}/maps/${encodeURIComponent(mapId)}/rounds`,
      { signal }
    );
  },

  getRoundStartState(
    matchId: string,
    mapId: string,
    roundNumber: number,
    signal?: AbortSignal
  ): Promise<RoundStartStateDto> {
    return requestJson<RoundStartStateDto>(
      `/api/v1/matches/${encodeURIComponent(matchId)}/maps/${encodeURIComponent(mapId)}/rounds/${roundNumber}`,
      { signal }
    );
  },

  getRoundEvents(
    matchId: string,
    mapId: string,
    roundNumber: number,
    params: { cursor?: number; afterCursor?: number } = {},
    signal?: AbortSignal
  ): Promise<RoundEventsResponse> {
    const query = new URLSearchParams();
    if (params.cursor !== undefined) {
      query.set("cursor", String(params.cursor));
    }
    if (params.afterCursor !== undefined) {
      query.set("after_cursor", String(params.afterCursor));
    }
    const qs = query.toString();
    const suffix = qs ? `?${qs}` : "";
    return requestJson<RoundEventsResponse>(
      `/api/v1/matches/${encodeURIComponent(matchId)}/maps/${encodeURIComponent(mapId)}/rounds/${roundNumber}/events${suffix}`,
      { signal }
    );
  },

  getRoundAnalysis(
    matchId: string,
    mapId: string,
    roundNumber: number,
    playbackContext: PlaybackContext = "ROUND_ACTIVE",
    signal?: AbortSignal
  ): Promise<CompletedRoundAnalysisDto> {
    const qs = new URLSearchParams({ playback_context: playbackContext }).toString();
    return requestJson<CompletedRoundAnalysisDto>(
      `/api/v1/matches/${encodeURIComponent(matchId)}/maps/${encodeURIComponent(mapId)}/rounds/${roundNumber}/analysis?${qs}`,
      { signal }
    );
  },

  postRoundExplanation(
    matchId: string,
    mapId: string,
    roundNumber: number,
    playbackContext: PlaybackContext = "ROUND_ACTIVE",
    signal?: AbortSignal
  ): Promise<ExplanationDeliverableDto> {
    return requestJson<ExplanationDeliverableDto>(
      `/api/v1/matches/${encodeURIComponent(matchId)}/maps/${encodeURIComponent(mapId)}/rounds/${roundNumber}/explanation`,
      {
        method: "POST",
        body: { playback_context: playbackContext },
        signal,
      }
    );
  },

  regenerateRoundExplanation(
    params: {
      matchId: string;
      mapId: string;
      roundNumber: number;
      playbackContext?: PlaybackContext;
    },
    signal?: AbortSignal
  ): Promise<FreshRegenerateResponseDto> {
    return requestJson<FreshRegenerateResponseDto>("/api/v1/explanations/regenerate", {
      method: "POST",
      body: {
        match_id: params.matchId,
        map_id: params.mapId,
        round_number: params.roundNumber,
        playback_context: params.playbackContext ?? "BUY_PHASE",
      },
      signal,
      timeoutMs: 20_000,
    });
  },

  getEvaluationStatus(signal?: AbortSignal): Promise<EvaluationStatusDto> {
    return requestJson<EvaluationStatusDto>("/api/v1/evaluation", { signal });
  },

  getIntegrationStatus(signal?: AbortSignal): Promise<IntegrationStatusResponseDto> {
    return requestJson<IntegrationStatusResponseDto>("/api/v1/integrations/status", { signal });
  },

  getRoundReviewMatches(
    signal?: AbortSignal,
    timeoutMs?: number
  ): Promise<RoundReviewMatchSummaryDto[]> {
    return requestJson<RoundReviewMatchSummaryDto[]>("/api/v1/round-review/matches", {
      signal,
      timeoutMs,
    });
  },

  getRoundReviewMapDetail(
    matchId: string,
    mapId: string,
    signal?: AbortSignal,
    timeoutMs?: number
  ): Promise<RoundReviewMapDetailDto> {
    return requestJson<RoundReviewMapDetailDto>(
      `/api/v1/round-review/matches/${encodeURIComponent(matchId)}/maps/${encodeURIComponent(mapId)}`,
      { signal, timeoutMs }
    );
  },

  getGridDiscoveredMatches(
    refresh = false,
    signal?: AbortSignal,
    timeoutMs?: number
  ): Promise<GridDiscoveryResponseDto> {
    const qs = refresh ? "?refresh=true" : "";
    return requestJson<GridDiscoveryResponseDto>(`/api/v1/round-review/grid-matches${qs}`, {
      signal,
      timeoutMs,
    });
  },
};
