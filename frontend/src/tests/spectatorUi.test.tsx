import { fireEvent, screen } from "@testing-library/dom";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { StatusBanner } from "@/components/common/StatusBanner";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";
import { InsightCard } from "@/components/insights/InsightCard";
import { ObjectiveAndFeed } from "@/components/replay/ObjectiveAndFeed";
import { ScoreboardBar } from "@/components/replay/ScoreboardBar";
import { TeamPanels } from "@/components/replay/TeamPanels";
import { createInitialReplayState, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto } from "@/types/api";

const MATCH_DETAIL: MatchDetailDto = {
  match_id: "match:1",
  dataset_id: "synth_1",
  display_name: "Vanguard vs Citadel",
  source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
  source_attribution: "Synthetic Fixture",
  is_synthetic: true,
  teams: [
    { team_id: "tA", name: "Vanguard", short_name: "VGD" },
    { team_id: "tB", name: "Citadel", short_name: "CTD" },
  ],
  roster: [
    { player_id: "p1", display_name: "Kiro", team_id: "tA", agent_name: "KAY/O" },
    { player_id: "p6", display_name: "Riven", team_id: "tB", agent_name: "Sage" },
  ],
  maps: [{ map_id: "map:1", map_name: "Haven", round_count: 10 }],
  replay_config: {
    playback_speeds: [1, 2, 4, 8],
    buy_phase_window_seconds: 30,
    timing_note: "Simulated",
  },
};

function makeBuyPhaseState(overrides: Partial<ReplayMachineState> = {}): ReplayMachineState {
  const base = createInitialReplayState(4, 30);
  return {
    ...base,
    lifecycle: "BUY_PHASE",
    matchId: "match:1",
    mapId: "map:1",
    roundNumber: 3,
    orderedRoundNumbers: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    roundStart: {
      match_id: "match:1",
      map_id: "map:1",
      round_number: 3,
      round_id: "r:3",
      source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
      score_before: { tA: 1, tB: 1 },
      attacking_team_id: "tA",
      defending_team_id: "tB",
      players: MATCH_DETAIL.roster,
      start_loadouts: [
        {
          player_id: "p1",
          display_name: "Kiro",
          team_id: "tA",
          primary_weapon_name: "Vandal",
          armor_name: "HEAVY",
          equipment_value: 3900,
        },
      ],
      team_equipment: [
        { team_id: "tA", equipment_value: 19500, valuation_method: "DERIVED_WEAPON_PLUS_ARMOR" },
        { team_id: "tB", equipment_value: 4000, valuation_method: "DERIVED_WEAPON_PLUS_ARMOR" },
      ],
      clock_available: true,
      timing_mode: "RECORDED_TIMESTAMPS",
      limitations: [],
    },
    currentPlayerStates: { p1: "DOWNED", p6: "UNKNOWN" },
    currentActiveCounts: { tA: 0, tB: null },
    currentSurvivingCounts: { tA: 1, tB: null },
    currentStateQuality: "UNCERTAIN",
    ...overrides,
  };
}

describe("spectator UI components", () => {
  it("renders score_before during active play and score_after only once completed analysis is ready", () => {
    const activeState = makeBuyPhaseState({
      lifecycle: "ROUND_ACTIVE",
      completedAnalysis: null,
    });
    const { rerender } = render(<ScoreboardBar matchDetail={MATCH_DETAIL} state={activeState} />);
    expect(screen.getByLabelText("Current score").textContent).toBe("1:1");
    expect(screen.getByText(/Round 3 \(3\/10\)/)).toBeInTheDocument();

    const doneState = makeBuyPhaseState({
      lifecycle: "BUY_PHASE",
      completedAnalysis: {
        match_id: "match:1",
        map_id: "map:1",
        round_number: 3,
        round_id: "r:3",
        availability_status: "READY",
        source_label: "SYNTHETIC",
        winner_team_id: "tA",
        ending_reason: "ELIMINATE",
        score_after: { tA: 2, tB: 1 },
        additional_triggers: [],
        evidence_available: true,
        contextual_facts: [],
        limitations: [],
      },
    });
    rerender(<ScoreboardBar matchDetail={MATCH_DETAIL} state={doneState} />);
    expect(screen.getByLabelText("Current score").textContent).toBe("2:1");
  });

  it("distinguishes DOWNED active vs surviving counts, uses credits, and renders null counts as Unavailable", () => {
    const state = makeBuyPhaseState();
    render(<TeamPanels matchDetail={MATCH_DETAIL} state={state} />);
    expect(screen.getByText("DOWNED")).toBeInTheDocument();
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
    expect(screen.getByText("(Surviving: 1)")).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();
    expect(screen.getByText(/19,500 cr/)).toBeInTheDocument();
    expect(screen.getAllByText("UNCERTAIN").length).toBeGreaterThan(0);
  });

  it("distinguishes defuse attempts from completed defuses in the event feed", () => {
    const state = makeBuyPhaseState({
      events: [
        {
          event_id: "ev:def_start",
          sequence_index: 1,
          event_type: "SPIKE_DEFUSE_STARTED",
          elapsed_seconds: 52.0,
          actor_player_id: "p6",
          actor_name: "Riven",
          alive_counts: { tA: 1, tB: 1 },
          player_states: { p1: "ALIVE", p6: "ALIVE" },
          active_player_counts: { tA: 1, tB: 1 },
          surviving_player_counts: { tA: 1, tB: 1 },
          state_quality: "RELIABLE",
          objective_status: "DEFUSING",
          objective_context: { status: "DEFUSING", site: "A", is_post_plant: true },
        },
      ],
    });
    render(<ObjectiveAndFeed state={state} />);
    expect(screen.getByText(/Riven started defusing \(attempt\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Defuse attempt — not completed/i)).toBeInTheDocument();
  });

  it("keeps normal rounds silent and distinguishes cached AI vs deterministic fallback", () => {
    const silentState = makeBuyPhaseState({
      explanation: {
        explanation_id: "e_norm",
        match_id: "match:1",
        map_id: "map:1",
        round_id: "r:1",
        round_number: 1,
        source_label: "SYNTHETIC",
        delivery_status: "SILENT_NORMAL_ROUND",
        generation_source: "NONE",
        additional_triggers: [],
        supporting_fact_ids: [],
        supporting_event_ids: [],
        cache_hit: false,
        schema_version: "2.2.0",
        rule_version: "1.0.0",
        prompt_version: "4b.1.0",
        renderer_version: "5.0.0",
        generated_at: "2026-12-04T00:00:00Z",
      },
    });
    const { rerender } = render(
      <InsightCard
        matchDetail={MATCH_DETAIL}
        state={silentState}
        onOpenEvidence={() => {}}
        onNextRound={() => {}}
        onRetryExplanation={() => {}}
      />
    );
    expect(screen.queryByRole("heading")).not.toBeInTheDocument();

    const fallbackState = makeBuyPhaseState({
      explanation: {
        explanation_id: "e_fb",
        match_id: "match:1",
        map_id: "map:1",
        round_id: "r:3",
        round_number: 3,
        source_label: "SYNTHETIC",
        delivery_status: "READY",
        generation_source: "DETERMINISTIC_SUMMARY",
        primary_trigger: "CLUTCH",
        additional_triggers: [],
        headline: "Verified fallback headline",
        explanation: "Deterministic summary text.",
        supporting_fact_ids: ["f1"],
        supporting_event_ids: [],
        cache_hit: false,
        schema_version: "2.2.0",
        rule_version: "1.0.0",
        prompt_version: "deterministic",
        renderer_version: "5.0.0",
        generated_at: "2026-12-04T00:00:00Z",
      },
    });
    rerender(
      <InsightCard
        matchDetail={MATCH_DETAIL}
        state={fallbackState}
        onOpenEvidence={() => {}}
        onNextRound={() => {}}
        onRetryExplanation={() => {}}
      />
    );
    expect(screen.getByText("Verified summary · deterministic fallback")).toBeInTheDocument();
    expect(screen.getByText("Verified fallback headline")).toBeInTheDocument();
  });

  it("resolves evidence facts and supporting events, flags unavailable refs, highlights events, and closes on Escape", () => {
    const onClose = vi.fn();
    const onHighlight = vi.fn();
    const state = makeBuyPhaseState({
      isEvidenceOpen: true,
      timingMode: "RECORDED_TIMESTAMPS",
      events: [
        {
          event_id: "ev:31",
          sequence_index: 5,
          event_type: "KILL",
          elapsed_seconds: 44.2,
          actor_player_id: "p1",
          actor_name: "Kiro",
          target_player_id: "p6",
          target_name: "Riven",
          alive_counts: { tA: 1, tB: 1 },
          player_states: { p1: "ALIVE", p6: "ELIMINATED" },
          active_player_counts: { tA: 1, tB: 1 },
          surviving_player_counts: { tA: 1, tB: 1 },
          state_quality: "RELIABLE",
          objective_status: "PLANTED",
          objective_context: { status: "PLANTED", site: "A", is_post_plant: true },
        },
      ],
      completedAnalysis: {
        match_id: "match:1",
        map_id: "map:1",
        round_number: 3,
        round_id: "r:3",
        availability_status: "READY",
        source_label: "SYNTHETIC",
        additional_triggers: [],
        evidence_available: true,
        contextual_facts: [
          {
            fact_id: "fact:open",
            fact_type: "OPENING_KILL",
            relevance_category: "OPENING",
            evidence_status: "OBSERVED",
            derivation_method: "first_kill",
            payload: {
              fact_type: "OPENING_KILL",
              killer_id: "p1",
              victim_id: "p6",
              weapon_name: "Vandal",
              elapsed_seconds: 44.2,
              opening_team_won: true,
              opening_lead_lost: false,
            },
            supporting_event_ids: ["ev:31", "ev:missing"],
            supporting_state_ids: [],
            limitations: [],
          },
        ],
        limitations: [],
      },
      explanation: {
        explanation_id: "e1",
        match_id: "match:1",
        map_id: "map:1",
        round_id: "r:3",
        round_number: 3,
        source_label: "SYNTHETIC",
        delivery_status: "READY",
        generation_source: "AI_NARRATIVE_PLAN",
        additional_triggers: [],
        headline: "Headline",
        explanation: "Body",
        supporting_fact_ids: ["fact:open"],
        supporting_event_ids: ["ev:31"],
        cache_hit: true,
        schema_version: "2.2.0",
        rule_version: "1.0.0",
        prompt_version: "4b.1.0",
        renderer_version: "5.0.0",
        generated_at: "2026-12-04T00:00:00Z",
      },
    });

    render(
      <EvidenceDrawer
        matchDetail={MATCH_DETAIL}
        state={state}
        onClose={onClose}
        onHighlightEvent={onHighlight}
      />
    );

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/Kiro eliminated Riven with Vandal/i)).toBeInTheDocument();
    expect(screen.getByText(/Unavailable reference \(ev:missing\)/i)).toBeInTheDocument();

    const evBtn = screen.getByRole("button", { name: /KILL · 44\.2s/i });
    fireEvent.click(evBtn);
    expect(onHighlight).toHaveBeenCalledWith("ev:31");

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders rate-limit 429 and permission 403 banners clearly with retry where appropriate", () => {
    const onRetry = vi.fn();
    const { rerender } = render(
      <StatusBanner
        error={{ errorCode: "RATE_LIMITED", message: "Too many requests", requestId: "req_1", status: 429 }}
        onRetry={onRetry}
      />
    );
    expect(screen.getByText(/Rate limit reached/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    rerender(
      <StatusBanner
        error={{ errorCode: "PERMISSION_DENIED", message: "Restricted", requestId: "req_2", status: 403 }}
        onRetry={onRetry}
      />
    );
    expect(screen.getByText(/Restricted dataset access denied/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Retry/i })).not.toBeInTheDocument();
  });
});
