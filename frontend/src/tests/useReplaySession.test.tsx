import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useReplaySession } from "@/hooks/useReplaySession";
import { RoundLensApiError, roundLensApi } from "@/lib/api/client";
import type {
  CompletedRoundAnalysisDto,
  DemoConfigDto,
  ExplanationDeliverableDto,
  MatchDetailDto,
  MatchSummaryDto,
  RoundEventsResponse,
  RoundNavigationResponse,
  RoundStartStateDto,
} from "@/types/api";

const DEMO_CFG: DemoConfigDto = {
  is_synthetic: true,
  source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
  default_match_id: "match:EXH",
  default_map_id: "map:EXH",
  default_round_number: 1,
  playback_speeds: [1, 2, 4, 8],
  buy_phase_window_seconds: 30,
  supported_trigger_categories: ["ADVANTAGE_REVERSAL", "CLUTCH", "ECONOMY_UPSET"],
  evidence_limitations: [],
  showcase_scenarios: [],
};

const MATCHES: MatchSummaryDto[] = [
  {
    match_id: "match:EXH",
    dataset_id: "exh",
    display_name: "Exhibition",
    source_classification: "TRUSTED_SYNTHETIC_FIXTURE",
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    source_attribution: "Synthetic",
    is_synthetic: true,
    public_display_permitted: true,
    teams: [
      { team_id: "tA", name: "Vanguard" },
      { team_id: "tB", name: "Citadel" },
    ],
    maps: [{ map_id: "map:EXH", map_name: "Haven", round_count: 1 }],
    capabilities: {
      ordered_kills: "VERIFIED",
      reliable_player_identities: "VERIFIED",
      reliable_alive_states: "VERIFIED",
      reliable_timestamps: "VERIFIED",
      starting_team_equipment_values: "VERIFIED",
      individual_loadouts: "VERIFIED",
      kill_weapons: "VERIFIED",
      objective_events: "VERIFIED",
      resurrection_handling: "NOT_EVALUATED",
      temporary_life_state_handling: "NOT_EVALUATED",
      verified_round_outcomes: "VERIFIED",
    },
  },
  {
    match_id: "match:STANDALONE_R8",
    dataset_id: "sc8",
    display_name: "Standalone Round 8",
    source_classification: "TRUSTED_SYNTHETIC_FIXTURE",
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    source_attribution: "Synthetic",
    is_synthetic: true,
    public_display_permitted: true,
    teams: [
      { team_id: "tA", name: "Vanguard" },
      { team_id: "tB", name: "Citadel" },
    ],
    maps: [{ map_id: "map:R8", map_name: "Ascent", round_count: 1 }],
    capabilities: {
      ordered_kills: "VERIFIED",
      reliable_player_identities: "VERIFIED",
      reliable_alive_states: "VERIFIED",
      reliable_timestamps: "MISSING",
      starting_team_equipment_values: "VERIFIED",
      individual_loadouts: "VERIFIED",
      kill_weapons: "VERIFIED",
      objective_events: "VERIFIED",
      resurrection_handling: "NOT_EVALUATED",
      temporary_life_state_handling: "NOT_EVALUATED",
      verified_round_outcomes: "VERIFIED",
    },
  },
];

function makeDetail(matchId: string, mapId: string): MatchDetailDto {
  return {
    match_id: matchId,
    dataset_id: matchId,
    display_name: matchId,
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    source_attribution: "Synthetic",
    is_synthetic: true,
    teams: [
      { team_id: "tA", name: "Vanguard" },
      { team_id: "tB", name: "Citadel" },
    ],
    roster: [],
    maps: [{ map_id: mapId, map_name: "Haven", round_count: 1 }],
    replay_config: {
      playback_speeds: [1, 2, 4, 8],
      buy_phase_window_seconds: 30,
      timing_note: "Recorded",
    },
  };
}

function makeStart(matchId: string, mapId: string, roundNumber: number): RoundStartStateDto {
  return {
    match_id: matchId,
    map_id: mapId,
    round_number: roundNumber,
    round_id: `r:${roundNumber}`,
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    score_before: { tA: 0, tB: 0 },
    attacking_team_id: "tA",
    defending_team_id: "tB",
    players: [],
    start_loadouts: [],
    team_equipment: [],
    clock_available: true,
    timing_mode: "RECORDED_TIMESTAMPS",
    limitations: [],
  };
}

function makeEvents(
  matchId: string,
  mapId: string,
  roundNumber: number,
  cursor: number,
  total: number
): RoundEventsResponse {
  return {
    match_id: matchId,
    map_id: mapId,
    round_number: roundNumber,
    round_id: `r:${roundNumber}`,
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    timing_mode: "RECORDED_TIMESTAMPS",
    total_competitive_events: total,
    cursor_applied: cursor,
    after_cursor: null,
    has_more: cursor < total,
    next_cursor: cursor < total ? cursor + 1 : null,
    events:
      cursor === 0
        ? []
        : [
            {
              event_id: `ev:${roundNumber}:1`,
              sequence_index: 0,
              event_type: "KILL",
              elapsed_seconds: 0.5,
              alive_counts: { tA: 5, tB: 4 },
              player_states: {},
              active_player_counts: { tA: 5, tB: 4 },
              surviving_player_counts: { tA: 5, tB: 4 },
              state_quality: "RELIABLE",
              objective_status: "NOT_PLANTED",
              objective_context: { status: "NOT_PLANTED", site: null, is_post_plant: false },
            },
          ],
    current_alive_counts: { tA: 5, tB: cursor === 0 ? 5 : 4 },
    current_player_states: {},
    current_active_player_counts: { tA: 5, tB: cursor === 0 ? 5 : 4 },
    current_surviving_player_counts: { tA: 5, tB: cursor === 0 ? 5 : 4 },
    current_state_quality: "RELIABLE",
    objective_status: "NOT_PLANTED",
    objective_context: { status: "NOT_PLANTED", site: null, is_post_plant: false },
    limitations: [],
  };
}

describe("useReplaySession hook lifecycle and race protections", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("completes ordinary playback without gameplay cleanup aborting analysis or explanation, and retries explanation without restarting", async () => {
    vi.spyOn(roundLensApi, "getDemoConfig").mockResolvedValue(DEMO_CFG);
    vi.spyOn(roundLensApi, "getMatches").mockResolvedValue(MATCHES);
    vi.spyOn(roundLensApi, "getEvaluationStatus").mockRejectedValue(
      new RoundLensApiError({ status: 503, errorCode: "EVAL_DOWN", message: "Eval down" })
    );
    vi.spyOn(roundLensApi, "getMatchDetail").mockResolvedValue(makeDetail("match:EXH", "map:EXH"));
    vi.spyOn(roundLensApi, "getRoundNavigation").mockResolvedValue({
      match_id: "match:EXH",
      map_id: "map:EXH",
      source_label: "SYNTHETIC",
      rounds: [
        {
          round_number: 1,
          round_id: "r:1",
          replay_available: true,
          is_complete: true,
          capabilities: MATCHES[0].capabilities,
        },
      ],
    } satisfies RoundNavigationResponse);
    vi.spyOn(roundLensApi, "getRoundStartState").mockResolvedValue(
      makeStart("match:EXH", "map:EXH", 1)
    );

    vi.spyOn(roundLensApi, "getRoundEvents").mockImplementation(async (_m, _mp, _r, params) => {
      const c = params?.cursor ?? 0;
      return makeEvents("match:EXH", "map:EXH", 1, c, 1);
    });

    const analysisResp: CompletedRoundAnalysisDto = {
      match_id: "match:EXH",
      map_id: "map:EXH",
      round_number: 1,
      round_id: "r:1",
      availability_status: "READY",
      source_label: "SYNTHETIC",
      winner_team_id: "tA",
      ending_reason: "ELIMINATE",
      score_after: { tA: 1, tB: 0 },
      round_classification: "UPSET",
      primary_trigger: "CLUTCH",
      additional_triggers: [],
      insight_quality: "MEANINGFUL_INSIGHT",
      evidence_available: true,
      contextual_facts: [],
      limitations: [],
    };
    const analysisSpy = vi
      .spyOn(roundLensApi, "getRoundAnalysis")
      .mockImplementation(async (_m, _mp, _r, _ctx, signal) => {
        await new Promise((res) => setTimeout(res, 30));
        expect(signal?.aborted).toBe(false);
        return analysisResp;
      });

    const expResp: ExplanationDeliverableDto = {
      explanation_id: "exp1",
      match_id: "match:EXH",
      map_id: "map:EXH",
      round_id: "r:1",
      round_number: 1,
      source_label: "SYNTHETIC",
      delivery_status: "READY",
      generation_source: "AI_NARRATIVE_PLAN",
      primary_trigger: "CLUTCH",
      additional_triggers: [],
      headline: "Clutch won",
      explanation: "Verified clutch explanation.",
      supporting_fact_ids: [],
      supporting_event_ids: [],
      cache_hit: true,
      schema_version: "2.2.0",
      rule_version: "1.0.0",
      prompt_version: "4b.1.0",
      renderer_version: "5.0.0",
      generated_at: "2026-12-04T00:00:00Z",
    };
    let expCalls = 0;
    vi.spyOn(roundLensApi, "postRoundExplanation").mockImplementation(async () => {
      expCalls += 1;
      if (expCalls === 1) {
        throw new RoundLensApiError({ status: 429, errorCode: "RATE_LIMITED", message: "Retry" });
      }
      return expResp;
    });

    const { result } = renderHook(() => useReplaySession());

    await waitFor(() => expect(result.current.state.lifecycle).toBe("READY"));
    // Optional evaluation error did NOT block main replay
    expect(result.current.evaluationError?.errorCode).toBe("EVAL_DOWN");

    act(() => {
      result.current.startReplay();
    });

    await waitFor(() => expect(result.current.state.lifecycle).toBe("BUY_PHASE"), {
      timeout: 4000,
    });
    expect(analysisSpy).toHaveBeenCalledTimes(1);
    expect(result.current.state.completedAnalysis?.score_after).toEqual({ tA: 1, tB: 0 });
    expect(result.current.state.explanationError?.errorCode).toBe("RATE_LIMITED");

    // Retry explanation ONLY -> preserves completed round, events, and score_after
    act(() => {
      result.current.retryExplanation();
    });

    await waitFor(() => expect(result.current.state.explanation?.headline).toBe("Clutch won"));
    expect(result.current.state.events).toHaveLength(1);
    expect(result.current.state.completedAnalysis?.score_after).toEqual({ tA: 1, tB: 0 });
  });

  it("loads standalone scenario actual round number (round 8) without requesting round 1", async () => {
    vi.spyOn(roundLensApi, "getDemoConfig").mockResolvedValue(DEMO_CFG);
    vi.spyOn(roundLensApi, "getMatches").mockResolvedValue(MATCHES);
    vi.spyOn(roundLensApi, "getEvaluationStatus").mockResolvedValue({
      disclosure: "Truthful",
      professional_data_permission_status: "BLOCKED",
      dimensions: [],
    });
    vi.spyOn(roundLensApi, "getMatchDetail").mockImplementation(async (mid) =>
      mid === "match:STANDALONE_R8"
        ? makeDetail("match:STANDALONE_R8", "map:R8")
        : makeDetail("match:EXH", "map:EXH")
    );
    vi.spyOn(roundLensApi, "getRoundNavigation").mockImplementation(async (mid) =>
      mid === "match:STANDALONE_R8"
        ? {
            match_id: "match:STANDALONE_R8",
            map_id: "map:R8",
            source_label: "SYNTHETIC",
            rounds: [
              {
                round_number: 8,
                round_id: "r:8",
                replay_available: true,
                is_complete: true,
                capabilities: MATCHES[1].capabilities,
              },
            ],
          }
        : {
            match_id: "match:EXH",
            map_id: "map:EXH",
            source_label: "SYNTHETIC",
            rounds: [
              {
                round_number: 1,
                round_id: "r:1",
                replay_available: true,
                is_complete: true,
                capabilities: MATCHES[0].capabilities,
              },
            ],
          }
    );
    const startSpy = vi
      .spyOn(roundLensApi, "getRoundStartState")
      .mockImplementation(async (mid, mp, rnum) => makeStart(mid, mp, rnum));
    vi.spyOn(roundLensApi, "getRoundEvents").mockImplementation(async (mid, mp, rnum, params) =>
      makeEvents(mid, mp, rnum, params?.cursor ?? 0, 1)
    );

    const { result } = renderHook(() => useReplaySession());
    await waitFor(() => expect(result.current.state.lifecycle).toBe("READY"));

    act(() => {
      result.current.selectMatch("match:STANDALONE_R8");
    });

    await waitFor(() =>
      expect(result.current.state.matchId).toBe("match:STANDALONE_R8")
    );
    await waitFor(() => expect(result.current.state.lifecycle).toBe("READY"));
    expect(result.current.state.roundNumber).toBe(8);
    expect(result.current.state.orderedRoundNumbers).toEqual([8]);
    expect(startSpy).not.toHaveBeenCalledWith(
      "match:STANDALONE_R8",
      "map:R8",
      1,
      expect.anything()
    );
  });
});
