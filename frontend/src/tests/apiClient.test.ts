import { afterEach, describe, expect, it, vi } from "vitest";
import { RoundLensApiError, getApiBaseUrl, roundLensApi } from "@/lib/api/client";

describe("roundLensApi client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("rejects missing NEXT_PUBLIC_API_BASE_URL or localhost targets on non-localhost production origins", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");
    vi.stubGlobal("window", {
      location: { hostname: "roundlens.vercel.app", protocol: "https:" },
    });
    expect(() => getApiBaseUrl()).toThrowError(RoundLensApiError);
    try {
      getApiBaseUrl();
    } catch (err) {
      expect((err as RoundLensApiError).errorCode).toBe("CONFIGURATION_ERROR");
    }

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
    expect(() => getApiBaseUrl()).toThrowError(RoundLensApiError);

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://roundlens-api.onrender.com/");
    expect(getApiBaseUrl()).toBe("https://roundlens-api.onrender.com");
  });

  it("encodes match and map IDs and parses structured API error envelopes", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error_code: "PERMISSION_DENIED",
          message: "Restricted dataset denied",
          request_id: "req-xyz",
        }),
        { status: 403, headers: { "Content-Type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      roundLensApi.getRoundStartState("match:A/B", "map:1", 2)
    ).rejects.toMatchObject({
      name: "RoundLensApiError",
      status: 403,
      errorCode: "PERMISSION_DENIED",
      requestId: "req-xyz",
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/matches/match%3AA%2FB/maps/map%3A1/rounds/2",
      expect.objectContaining({ method: "GET" })
    );
  });

  it("marks caller AbortController cancellations cleanly as isAborted", async () => {
    const controller = new AbortController();
    controller.abort();

    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new DOMException("Aborted", "AbortError"))
    );

    try {
      await roundLensApi.getDemoConfig(controller.signal);
      expect.unreachable("Expected abort error");
    } catch (err) {
      expect(err).toBeInstanceOf(RoundLensApiError);
      expect((err as RoundLensApiError).isAborted).toBe(true);
    }
  });
});
