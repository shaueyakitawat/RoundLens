import { describe, expect, it } from "vitest";
import {
  extractAdvantageReversalVisual,
  extractClutchVisual,
  extractEconomyUpsetVisual,
  formatContextualFact,
} from "@/lib/formatting/evidence";
import {
  createInitialReplayState,
  mergeUniqueEvents,
  replayReducer,
} from "@/lib/replay/stateMachine";
import { computeNextEventDelayMs, formatElapsedTime } from "@/lib/replay/timing";
import type {
  CompletedRoundAnalysisDto,
  ExplanationDeliverableDto,
  PublicContextualFactDto,
  ReplayEventDto,
  RoundEventsResponse,
  RoundStartStateDto,
} from "@/types/api";

function makeEvent(seq: number, id = `ev:${seq}`, elapsed: number | null = seq * 2): ReplayEventDto {
  return {
    event_id: id,
    sequence_index: seq,
    event_type: "KILL",
    elapsed_seconds: elapsed,
    actor_player_id: "p1",
    actor_name: "A1",
    target_player_id: "p6",
    target_name: "B1",
    team_id: "tA",
    weapon_name: "Vandal",
    site: null,
    alive_counts: { tA: 5, tB: 4 },
    player_states: { p1: "ALIVE", p6: "ELIMINATED" },
    active_player_counts: { tA: 5, tB: 4 },
    surviving_player_counts: { tA: 5, tB: 4 },
    state_quality: "RELIABLE",
    objective_status: "NOT_PLANTED",
    objective_context: { status: "NOT_PLANTED", site: null, is_post_plant: false },
  };
}

function makeStartState(roundNumber = 1): RoundStartStateDto {
  return {
    match_id: "match:1",
    map_id: "map:1",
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

function makeEventsResp(cursor: number, total: number, events: ReplayEventDto[]): RoundEventsResponse {
  return {
    match_id: "match:1",
    map_id: "map:1",
    round_number: 1,
    round_id: "r:1",
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    timing_mode: "RECORDED_TIMESTAMPS",
    total_competitive_events: total,
    cursor_applied: cursor,
    after_cursor: null,
    has_more: cursor < total,
    next_cursor: cursor < total ? cursor + 1 : null,
    events,
    current_alive_counts: { tA: 5, tB: 5 },
    current_player_states: { p1: "ALIVE", p6: "ALIVE" },
    current_active_player_counts: { tA: 5, tB: 5 },
    current_surviving_player_counts: { tA: 5, tB: 5 },
    current_state_quality: "RELIABLE",
    objective_status: "NOT_PLANTED",
    objective_context: { status: "NOT_PLANTED", site: null, is_post_plant: false },
    limitations: [],
  };
}

describe("replay state machine", () => {
  it("transitions cleanly through READY -> ROUND_ACTIVE -> ROUND_COMPLETE -> BUY_PHASE -> MATCH_COMPLETE", () => {
    let state = createInitialReplayState(4, 30);
    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 1,
      totalRounds: 1,
    });
    expect(state.lifecycle).toBe("LOADING");

    const gen = state.sessionGeneration;
    state = replayReducer(state, {
      type: "ROUND_LOADED",
      sessionGeneration: gen,
      roundStart: makeStartState(1),
      initialEvents: makeEventsResp(0, 1, []),
    });
    expect(state.lifecycle).toBe("READY");

    state = replayReducer(state, { type: "START_PLAYBACK" });
    expect(state.lifecycle).toBe("ROUND_ACTIVE");

    state = replayReducer(state, { type: "PAUSE" });
    expect(state.isPaused).toBe(true);
    state = replayReducer(state, { type: "RESUME" });
    expect(state.isPaused).toBe(false);

    state = replayReducer(state, {
      type: "APPLY_EVENTS_SLICE",
      sessionGeneration: gen,
      response: makeEventsResp(1, 1, [makeEvent(0)]),
      mode: "APPEND",
    });
    expect(state.displayedCursor).toBe(1);
    expect(state.events).toHaveLength(1);

    state = replayReducer(state, {
      type: "COMPLETE_ROUND_STREAM",
      sessionGeneration: gen,
    });
    expect(state.lifecycle).toBe("ROUND_COMPLETE");

    const analysis: CompletedRoundAnalysisDto = {
      match_id: "match:1",
      map_id: "map:1",
      round_number: 1,
      round_id: "r:1",
      availability_status: "READY",
      source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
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
    state = replayReducer(state, {
      type: "APPLY_COMPLETED_OUTCOME",
      sessionGeneration: gen,
      analysis,
      enterBuyPhase: true,
    });
    expect(state.lifecycle).toBe("BUY_PHASE");
    expect(state.buyPhaseRemainingSeconds).toBe(30);

    // Tick buy phase down to 0 on final round -> transitions cleanly to MATCH_COMPLETE
    state = replayReducer(state, { type: "TICK_BUY_PHASE", elapsedSeconds: 30 });
    expect(state.lifecycle).toBe("MATCH_COMPLETE");
  });

  it("rejects stale async responses from an earlier session generation and clears prior insights on round change", () => {
    let state = createInitialReplayState(4, 30);
    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 2,
      totalRounds: 10,
    });
    const oldGen = state.sessionGeneration;

    // Switch to Round 3 immediately
    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 3,
      totalRounds: 10,
    });
    const newGen = state.sessionGeneration;
    expect(newGen).toBeGreaterThan(oldGen);

    // Late response from oldGen must be ignored
    const afterStale = replayReducer(state, {
      type: "ROUND_LOADED",
      sessionGeneration: oldGen,
      roundStart: makeStartState(2),
      initialEvents: makeEventsResp(0, 5, []),
    });
    expect(afterStale).toEqual(state);

    const lateExplanation: ExplanationDeliverableDto = {
      explanation_id: "exp_old",
      match_id: "match:1",
      map_id: "map:1",
      round_id: "r:2",
      round_number: 2,
      source_label: "SYNTHETIC",
      delivery_status: "READY",
      generation_source: "AI_NARRATIVE_PLAN",
      additional_triggers: [],
      headline: "Stale headline",
      explanation: "Stale prose",
      supporting_fact_ids: [],
      supporting_event_ids: [],
      cache_hit: true,
      schema_version: "2.2.0",
      rule_version: "1.0.0",
      prompt_version: "4b.1.0",
      renderer_version: "5.0.0",
      generated_at: "2026-12-04T00:00:00Z",
    };
    expect(
      replayReducer(state, {
        type: "APPLY_EXPLANATION",
        sessionGeneration: oldGen,
        explanation: lateExplanation,
      }).explanation
    ).toBeNull();
  });

  it("deduplicates events by event_id and preserves sequence order", () => {
    const merged = mergeUniqueEvents(
      [makeEvent(2, "ev:2"), makeEvent(0, "ev:0")],
      [makeEvent(1, "ev:1"), makeEvent(2, "ev:2")]
    );
    expect(merged.map((e) => e.event_id)).toEqual(["ev:0", "ev:1", "ev:2"]);
  });

  it("computes recorded vs simulated timing delays accurately", () => {
    const e1 = makeEvent(0, "e1", 10);
    const e2 = makeEvent(1, "e2", 14);
    expect(
      computeNextEventDelayMs({
        prevEvent: e1,
        nextEvent: e2,
        timingMode: "RECORDED_TIMESTAMPS",
        speed: 4,
      })
    ).toBe(1000);

    expect(
      computeNextEventDelayMs({
        prevEvent: e1,
        nextEvent: makeEvent(1, "e2", null),
        timingMode: "ORDER_BASED_SIMULATION",
        speed: 4,
      })
    ).toBe(400);

    expect(formatElapsedTime(12.5, "ORDER_BASED_SIMULATION")).toBe("Sim. order");
    expect(formatElapsedTime(12.5, "RECORDED_TIMESTAMPS")).toBe("12.5s");
  });
});

describe("evidence formatting and trigger visuals", () => {
  const teams = [
    { team_id: "tA", name: "Vanguard" },
    { team_id: "tB", name: "Citadel" },
  ];
  const players = [
    { player_id: "p1", display_name: "Kiro", team_id: "tA" },
    { player_id: "p6", display_name: "Riven", team_id: "tB" },
  ];

  it("extracts trigger visuals from verified facts and returns null if absent", () => {
    const facts: PublicContextualFactDto[] = [
      {
        fact_id: "f1",
        fact_type: "ADVANTAGE_PEAK",
        relevance_category: "NUMERICAL_SWING",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: { leader_team_id: "tB", leader_alive_count: 5, opponent_alive_count: 3, advantage_margin: 2 },
        supporting_event_ids: ["ev:1"],
        supporting_state_ids: [],
        limitations: [],
      },
      {
        fact_id: "f2",
        fact_type: "EQUIPMENT_DISPARITY",
        relevance_category: "EQUIPMENT_WEAPON",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          winner_team_id: "tB",
          loser_team_id: "tA",
          winner_equipment_value: 4000,
          loser_equipment_value: 19500,
          winner_to_loser_ratio: 0.205,
        },
        supporting_event_ids: [],
        supporting_state_ids: ["s0"],
        limitations: [],
      },
    ];

    const adv = extractAdvantageReversalVisual(facts, teams);
    expect(adv?.peakRatioLabel).toBe("5v3");
    expect(extractClutchVisual(facts, teams, players)).toBeNull();

    const eco = extractEconomyUpsetVisual(facts, teams);
    expect(eco?.winnerEquipment).toBe(4000);
    expect(eco?.loserEquipment).toBe(19500);
  });

  it("handles unrecognized fact types gracefully without inventing claims", () => {
    const unknownFact: PublicContextualFactDto = {
      fact_id: "f_unk",
      fact_type: "CUSTOM_NEW_FACT",
      relevance_category: "TIMING",
      evidence_status: "OBSERVED",
      derivation_method: "custom_rule",
      payload: { custom_metric: 42 },
      supporting_event_ids: [],
      supporting_state_ids: [],
      limitations: [],
    };
    const formatted = formatContextualFact(unknownFact, teams, players);
    expect(formatted.title).toContain("CUSTOM_NEW_FACT");
    expect(formatted.metrics[0]?.value).toBe("42");
  });
});
