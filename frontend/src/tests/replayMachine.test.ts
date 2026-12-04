import { describe, expect, it } from "vitest";
import {
  extractAdvantageReversalVisual,
  extractClutchVisual,
  extractEconomyUpsetVisual,
  formatContextualFact,
} from "@/lib/formatting/evidence";
import {
  createInitialReplayState,
  getNavigationPosition,
  isLastNavigationRound,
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

function makeEventsResp(
  cursor: number,
  total: number,
  events: ReplayEventDto[],
  roundNumber = 1
): RoundEventsResponse {
  return {
    match_id: "match:1",
    map_id: "map:1",
    round_number: roundNumber,
    round_id: `r:${roundNumber}`,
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
  it("transitions cleanly through READY -> ROUND_ACTIVE -> ROUND_COMPLETE -> BUY_PHASE -> MATCH_COMPLETE using orderedRoundNumbers", () => {
    let state = createInitialReplayState(4, 30);
    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 8,
      orderedRoundNumbers: [8],
    });
    expect(state.lifecycle).toBe("LOADING");
    expect(getNavigationPosition(state)).toEqual({ index: 1, total: 1 });
    expect(isLastNavigationRound(state)).toBe(true);

    const gen = state.sessionGeneration;
    state = replayReducer(state, {
      type: "ROUND_LOADED",
      sessionGeneration: gen,
      mapId: "map:1",
      orderedRoundNumbers: [8],
      roundStart: makeStartState(8),
      initialEvents: makeEventsResp(0, 1, [], 8),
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
      cursorEpoch: state.cursorEpoch,
      expectedCursor: 1,
      response: makeEventsResp(1, 1, [makeEvent(0)], 8),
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
      round_number: 8,
      round_id: "r:8",
      availability_status: "READY",
      source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
      winner_team_id: "tA",
      ending_reason: "ELIMINATE",
      score_after: { tA: 4, tB: 4 },
      round_classification: "UPSET",
      primary_trigger: "ECONOMY_UPSET",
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
    });
    expect(state.lifecycle).toBe("BUY_PHASE");
    expect(state.buyPhaseRemainingSeconds).toBe(30);

    // Tick buy phase down to 0 on final standalone round -> transitions cleanly to MATCH_COMPLETE
    state = replayReducer(state, { type: "TICK_BUY_PHASE", elapsedSeconds: 30 });
    expect(state.lifecycle).toBe("MATCH_COMPLETE");
  });

  it("rejects stale same-round APPEND responses after BEGIN_SEEK increments cursorEpoch", () => {
    let state = createInitialReplayState(4, 30);
    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 1,
      orderedRoundNumbers: [1, 2],
    });
    const gen = state.sessionGeneration;
    state = replayReducer(state, {
      type: "ROUND_LOADED",
      sessionGeneration: gen,
      mapId: "map:1",
      orderedRoundNumbers: [1, 2],
      roundStart: makeStartState(1),
      initialEvents: makeEventsResp(0, 5, [], 1),
      autoStart: true,
    });
    const staleEpoch = state.cursorEpoch;
    const seekEpoch = staleEpoch + 1;

    state = replayReducer(state, {
      type: "BEGIN_SEEK",
      sessionGeneration: gen,
      cursorEpoch: seekEpoch,
      targetCursor: 0,
    });
    expect(state.isBuffering).toBe(true);

    // Stale lookahead APPEND from staleEpoch must be rejected
    const afterStaleAppend = replayReducer(state, {
      type: "APPLY_EVENTS_SLICE",
      sessionGeneration: gen,
      cursorEpoch: staleEpoch,
      expectedCursor: 1,
      response: makeEventsResp(1, 5, [makeEvent(0)], 1),
      mode: "APPEND",
    });
    expect(afterStaleAppend).toEqual(state);
  });

  it("rejects stale async responses from an earlier session generation", () => {
    let state = createInitialReplayState(4, 30);
    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 2,
      orderedRoundNumbers: [1, 2, 3],
    });
    const oldGen = state.sessionGeneration;

    state = replayReducer(state, {
      type: "BEGIN_SESSION",
      matchId: "match:1",
      mapId: "map:1",
      roundNumber: 3,
      orderedRoundNumbers: [1, 2, 3],
    });

    const afterStale = replayReducer(state, {
      type: "ROUND_LOADED",
      sessionGeneration: oldGen,
      mapId: "map:1",
      orderedRoundNumbers: [1, 2, 3],
      roundStart: makeStartState(2),
      initialEvents: makeEventsResp(0, 5, [], 2),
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

describe("backend-aligned evidence formatting and trigger visuals", () => {
  const teams = [
    { team_id: "tA", name: "Vanguard" },
    { team_id: "tB", name: "Citadel" },
  ];
  const players = [
    { player_id: "p1", display_name: "Kiro", team_id: "tA" },
    { player_id: "p6", display_name: "Riven", team_id: "tB" },
  ];

  it("extracts ADVANTAGE_REVERSAL visual using exact backend fields and filters bursts to winning_team_id", () => {
    const facts: PublicContextualFactDto[] = [
      {
        fact_id: "f_peak",
        fact_type: "ADVANTAGE_PEAK",
        relevance_category: "NUMERICAL_SWING",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "ADVANTAGE_PEAK",
          losing_team_id: "tB",
          winning_team_id: "tA",
          loser_surviving: 5,
          winner_surviving: 3,
          advantage_margin: 2,
          earliest_loser_surviving: 5,
          earliest_winner_surviving: 3,
          surviving_loser_player_ids: [],
          surviving_winner_player_ids: [],
        },
        supporting_event_ids: ["ev:1"],
        supporting_state_ids: [],
        limitations: [],
      },
      {
        fact_id: "f_parity",
        fact_type: "PARITY_RESTORED",
        relevance_category: "NUMERICAL_SWING",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "PARITY_RESTORED",
          restoring_player_id: "p1",
          alive_at_parity: { tA: 3, tB: 3 },
          seconds_from_earliest_advantage: 1.5,
        },
        supporting_event_ids: ["ev:2"],
        supporting_state_ids: [],
        limitations: [],
      },
      {
        fact_id: "f_transfer",
        fact_type: "ADVANTAGE_TRANSFERRED",
        relevance_category: "NUMERICAL_SWING",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "ADVANTAGE_TRANSFERRED",
          winning_team_id: "tA",
          losing_team_id: "tB",
          transferring_player_id: "p1",
          alive_after_transfer: { tA: 3, tB: 2 },
        },
        supporting_event_ids: ["ev:3"],
        supporting_state_ids: [],
        limitations: [],
      },
      // Unrelated burst by losing team tB must be ignored!
      {
        fact_id: "f_burst_loser",
        fact_type: "UNANSWERED_ELIMINATION_SEQUENCE",
        relevance_category: "UNANSWERED_RUN",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "UNANSWERED_ELIMINATION_SEQUENCE",
          team_id: "tB",
          elimination_count: 2,
          killer_ids: ["p6", "p6"],
          victim_ids: ["p1", "p1"],
          weapons: ["Vandal", "Vandal"],
          duration_seconds: 1.1,
          resurrection_during_sequence: false,
        },
        supporting_event_ids: [],
        supporting_state_ids: [],
        limitations: [],
      },
      {
        fact_id: "f_burst_winner",
        fact_type: "UNANSWERED_ELIMINATION_SEQUENCE",
        relevance_category: "UNANSWERED_RUN",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "UNANSWERED_ELIMINATION_SEQUENCE",
          team_id: "tA",
          elimination_count: 3,
          killer_ids: ["p1", "p1", "p1"],
          victim_ids: ["p6", "p6", "p6"],
          weapons: ["Vandal", "Vandal", "Vandal"],
          duration_seconds: 3.8,
          resurrection_during_sequence: false,
        },
        supporting_event_ids: [],
        supporting_state_ids: [],
        limitations: [],
      },
    ];

    const adv = extractAdvantageReversalVisual(facts, teams);
    expect(adv).toEqual({
      peakLeaderTeamName: "Citadel",
      disadvantagedTeamName: "Vanguard",
      peakRatioLabel: "5v3",
      parityCountLabel: "3v3",
      transferCountLabel: "3v2",
      burstDurationSeconds: 3.8,
      burstKillCount: 3,
      resurrectionAssisted: false,
    });
  });

  it("extracts CLUTCH_PERFORMANCE and EQUIPMENT_DISPARITY using exact backend schema fields", () => {
    const facts: PublicContextualFactDto[] = [
      {
        fact_id: "f_clutch",
        fact_type: "CLUTCH_PERFORMANCE",
        relevance_category: "INDIVIDUAL_CONTRIBUTION",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "CLUTCH_PERFORMANCE",
          clutch_player_id: "p6",
          winning_team_id: "tB",
          losing_team_id: "tA",
          opponent_count: 2,
          initial_opponent_count: 2,
          remaining_opponent_ids: ["p1", "p2"],
          clutch_category: "1v2",
          starting_objective_state: "PLANTED",
          subsequent_clutch_player_kills: 2,
          objective_interaction_count: 1,
          ending_reason: "DEFUSE",
        },
        supporting_event_ids: [],
        supporting_state_ids: [],
        limitations: [],
      },
      {
        fact_id: "f_eco",
        fact_type: "EQUIPMENT_DISPARITY",
        relevance_category: "EQUIPMENT_WEAPON",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "EQUIPMENT_DISPARITY",
          winning_team_id: "tB",
          losing_team_id: "tA",
          winner_equipment_value: 4000,
          loser_equipment_value: 19500,
          equipment_ratio: 0.205,
          equipment_value_difference: -15500,
          valuation_method: "DERIVED_WEAPON_PLUS_ARMOR",
          utility_excluded: true,
          winner_starting_weapons: ["Sheriff"],
          loser_starting_weapons: ["Vandal"],
          damaged_armor_uncertainty: false,
        },
        supporting_event_ids: [],
        supporting_state_ids: ["s0"],
        limitations: [],
      },
    ];

    const clutch = extractClutchVisual(facts, teams, players);
    expect(clutch?.playerName).toBe("Riven");
    expect(clutch?.defeatedLabel).toBe("1v2");
    expect(clutch?.killsInClutch).toBe(2);
    expect(clutch?.objectiveCompleted).toBe(true);

    const eco = extractEconomyUpsetVisual(facts, teams);
    expect(eco?.winnerEquipment).toBe(4000);
    expect(eco?.loserEquipment).toBe(19500);
    expect(eco?.ratioValue).toBe(0.205);
  });

  it("handles UNDER_EQUIPPED_KILL_WEAPONS, RESURRECTION_IMPACT, and unrecognized fact types safely", () => {
    const underEq: PublicContextualFactDto = {
      fact_id: "f_ue",
      fact_type: "UNDER_EQUIPPED_KILL_WEAPONS",
      relevance_category: "EQUIPMENT_WEAPON",
      evidence_status: "OBSERVED",
      derivation_method: "test",
      payload: {
        fact_type: "UNDER_EQUIPPED_KILL_WEAPONS",
        team_id: "tB",
        kill_weapons: [
          {
            event_id: "ev:1",
            killer_id: "p6",
            victim_id: "p1",
            weapon_name: "Sheriff",
            weapon_price: 800,
          },
        ],
        unknown_weapon_count: 0,
        verified_priced_kill_count: 1,
        team_equipment_disparity_verified: true,
        opponent_held_weapon_unavailable: true,
      },
      supporting_event_ids: ["ev:1"],
      supporting_state_ids: [],
      limitations: [],
    };
    const fUe = formatContextualFact(underEq, teams, players);
    expect(fUe.summary).toContain("Sheriff");

    const rev: PublicContextualFactDto = {
      fact_id: "f_rev",
      fact_type: "RESURRECTION_IMPACT",
      relevance_category: "RESURRECTION_TEMP_STATE",
      evidence_status: "DERIVED",
      derivation_method: "test",
      payload: {
        fact_type: "RESURRECTION_IMPACT",
        reviver_id: "p6",
        revived_player_id: "p1",
        subsequent_kills_by_revived_player: 2,
        subsequent_spike_plant_by_revived_player: false,
        subsequent_defuse_action_by_revived_player: false,
      },
      supporting_event_ids: ["ev:2"],
      supporting_state_ids: [],
      limitations: [],
    };
    const fRev = formatContextualFact(rev, teams, players);
    expect(fRev.summary).toContain("Riven revived Kiro");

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

  it("does not mark objectiveCompleted=true from stopped defuse interactions or attach disjoint reversal bursts", () => {
    const clutchWithStoppedDefuse: PublicContextualFactDto[] = [
      {
        fact_id: "f_clutch_elim",
        fact_type: "CLUTCH_PERFORMANCE",
        relevance_category: "INDIVIDUAL_CONTRIBUTION",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "CLUTCH_PERFORMANCE",
          clutch_player_id: "p6",
          winning_team_id: "tB",
          opponent_count: 2,
          subsequent_clutch_player_kills: 2,
          ending_reason: "ELIMINATE",
          objective_interaction_count: 1,
        },
        supporting_event_ids: ["ev:10"],
        supporting_state_ids: ["s10"],
        limitations: [],
      },
    ];
    const clutchVisual = extractClutchVisual(clutchWithStoppedDefuse, teams, players);
    expect(clutchVisual?.objectiveCompleted).toBe(false);
    expect(clutchVisual?.endingReason).toBe("ELIMINATE");

    const reversalWithDisjointBurst: PublicContextualFactDto[] = [
      {
        fact_id: "f_peak_only",
        fact_type: "ADVANTAGE_PEAK",
        relevance_category: "NUMERICAL_SWING",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "ADVANTAGE_PEAK",
          losing_team_id: "tB",
          winning_team_id: "tA",
          loser_surviving: 4,
          winner_surviving: 2,
          advantage_margin: 2,
        },
        supporting_event_ids: ["ev:1"],
        supporting_state_ids: [],
        limitations: [],
      },
      {
        fact_id: "f_disjoint_burst",
        fact_type: "UNANSWERED_ELIMINATION_SEQUENCE",
        relevance_category: "UNANSWERED_RUN",
        evidence_status: "DERIVED",
        derivation_method: "test",
        payload: {
          fact_type: "UNANSWERED_ELIMINATION_SEQUENCE",
          team_id: "tA",
          elimination_count: 2,
          duration_seconds: 1.4,
        },
        supporting_event_ids: ["ev:99"],
        supporting_state_ids: [],
        limitations: [],
      },
    ];
    const advVisual = extractAdvantageReversalVisual(
      reversalWithDisjointBurst,
      teams,
      new Set(["f_peak_only"])
    );
    expect(advVisual?.burstKillCount).toBeNull();
    expect(advVisual?.burstDurationSeconds).toBeNull();
  });
});
