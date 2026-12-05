import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InsightCard } from "@/components/insights/InsightCard";
import { createInitialReplayState, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { FreshGenerationUiState } from "@/hooks/useReplaySession";
import type { MatchDetailDto } from "@/types/api";

const SYNTH_DETAIL: MatchDetailDto = {
  match_id: "match:SYNTH_EXHIBITION_01",
  dataset_id: "synthetic_exhibition_haven",
  display_name: "Vanguard vs Citadel — Haven",
  source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
  source_attribution: "Synthetic fixture.",
  tournament_name: "Exhibition",
  is_synthetic: true,
  teams: [
    { team_id: "tA", name: "Vanguard", short_name: "VAN" },
    { team_id: "tB", name: "Citadel", short_name: "CIT" },
  ],
  roster: [],
  maps: [{ map_id: "map:exh", map_name: "Haven", round_count: 10 }],
  replay_config: {
    playback_speeds: [1, 2, 4, 8],
    buy_phase_window_seconds: 30,
    timing_note: "Recorded",
  },
};

function makeCompletedState(overrides: Partial<ReplayMachineState> = {}): ReplayMachineState {
  return {
    ...createInitialReplayState(4, 30),
    lifecycle: "BUY_PHASE",
    matchId: SYNTH_DETAIL.match_id,
    mapId: "map:exh",
    roundNumber: 3,
    orderedRoundNumbers: [1, 2, 3],
    completedAnalysis: {
      match_id: SYNTH_DETAIL.match_id,
      map_id: "map:exh",
      round_number: 3,
      round_id: "r3",
      availability_status: "READY",
      source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
      winner_team_id: "tA",
      ending_reason: "ELIMINATION",
      score_after: { tA: 2, tB: 1 },
      round_classification: "UPSET",
      primary_trigger: "ADVANTAGE_REVERSAL",
      additional_triggers: [],
      insight_quality: "MEANINGFUL_INSIGHT",
      evidence_available: true,
      contextual_facts: [],
      limitations: [],
    },
    explanation: {
      explanation_id: "exp_1",
      match_id: SYNTH_DETAIL.match_id,
      map_id: "map:exh",
      round_id: "r3",
      round_number: 3,
      source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
      delivery_status: "READY",
      generation_source: "AI_NARRATIVE_PLAN",
      round_classification: "UPSET",
      primary_trigger: "ADVANTAGE_REVERSAL",
      additional_triggers: [],
      insight_quality: "MEANINGFUL_INSIGHT",
      headline: "Vanguard turned a 3v5 deficit in Round 3",
      explanation: "Three unanswered eliminations in 3.8s flipped a 3v5 Citadel lead into a Vanguard round win.",
      supporting_fact_ids: ["f1", "f2"],
      supporting_event_ids: ["e1"],
      model_identifier: "gemini-2.5-flash",
      uncertainty_notice: null,
      cache_hit: true,
      schema_version: "2.2.0",
      rule_version: "1.0.0",
      prompt_version: "4b.1",
      renderer_version: "4b.2",
      generated_at: "2026-12-05T00:00:00Z",
    },
    ...overrides,
  };
}

describe("Controlled live Gemini insight regeneration UI", () => {
  it("shows 'Generate fresh AI insight' only on eligible synthetic upset rounds and disables while generating", () => {
    const onRegenerate = vi.fn();
    const { rerender } = render(
      <InsightCard
        matchDetail={SYNTH_DETAIL}
        state={makeCompletedState()}
        freshGeneration={{ isGenerating: false, response: null, errorMessage: null }}
        onOpenEvidence={vi.fn()}
        onNextRound={vi.fn()}
        onRetryExplanation={vi.fn()}
        onRegenerateExplanation={onRegenerate}
      />
    );

    const btn = screen.getByRole("button", { name: /Generate fresh AI insight/i });
    expect(btn).toBeEnabled();
    fireEvent.click(btn);
    expect(onRegenerate).toHaveBeenCalledTimes(1);

    // Loading state disables duplicate submissions & preserves existing explanation prose
    rerender(
      <InsightCard
        matchDetail={SYNTH_DETAIL}
        state={makeCompletedState()}
        freshGeneration={{ isGenerating: true, response: null, errorMessage: null }}
        onOpenEvidence={vi.fn()}
        onNextRound={vi.fn()}
        onRetryExplanation={vi.fn()}
        onRegenerateExplanation={onRegenerate}
      />
    );
    expect(screen.getByRole("button", { name: /Generating with Gemini/i })).toBeDisabled();
    expect(screen.getByText("Vanguard turned a 3v5 deficit in Round 3")).toBeInTheDocument();

    // Non-synthetic match must never display the fresh-generation action
    rerender(
      <InsightCard
        matchDetail={{ ...SYNTH_DETAIL, is_synthetic: false }}
        state={makeCompletedState()}
        freshGeneration={{ isGenerating: false, response: null, errorMessage: null }}
        onOpenEvidence={vi.fn()}
        onNextRound={vi.fn()}
        onRetryExplanation={vi.fn()}
        onRegenerateExplanation={onRegenerate}
      />
    );
    expect(screen.queryByRole("button", { name: /Generate fresh AI insight/i })).not.toBeInTheDocument();
  });

  it("displays genuine latency/verification metadata after fresh success and preserves insight on failure", () => {
    const baseState = makeCompletedState();
    const freshUi: FreshGenerationUiState = {
      isGenerating: false,
      errorMessage: null,
      response: {
        fresh_status: "FRESH_AI_EXPLANATION",
        fallback_preserved: false,
        cache_status: "FRESHLY_GENERATED",
        grounding_validation_status: "PASSED",
        generation_latency_ms: 412.7,
        token_usage: { input_tokens: 180, output_tokens: 55, total_tokens: 235 },
        model_identifier: "gemini-2.5-flash",
        budget_used: 1,
        budget_limit: 30,
        budget_remaining: 29,
        message: "Generated freshly with Gemini.",
      },
    };

    const { rerender } = render(
      <InsightCard
        matchDetail={SYNTH_DETAIL}
        state={{
          ...baseState,
          explanation: { ...baseState.explanation!, cache_hit: false },
        }}
        freshGeneration={freshUi}
        onOpenEvidence={vi.fn()}
        onNextRound={vi.fn()}
        onRetryExplanation={vi.fn()}
        onRegenerateExplanation={vi.fn()}
      />
    );

    expect(screen.getByText("Generated with Gemini · Freshly generated")).toBeInTheDocument();
    expect(screen.getByText("413 ms")).toBeInTheDocument();
    expect(screen.getByText(/Evidence verified/)).toBeInTheDocument();
    expect(screen.getByText("235 tokens")).toBeInTheDocument();

    // Failure notice preserves existing explanation cleanly
    rerender(
      <InsightCard
        matchDetail={SYNTH_DETAIL}
        state={baseState}
        freshGeneration={{
          isGenerating: false,
          response: null,
          errorMessage: "Daily fresh AI budget exhausted (30/30); retained existing precomputed insight.",
        }}
        onOpenEvidence={vi.fn()}
        onNextRound={vi.fn()}
        onRetryExplanation={vi.fn()}
        onRegenerateExplanation={vi.fn()}
      />
    );

    expect(screen.getByText("Vanguard turned a 3v5 deficit in Round 3")).toBeInTheDocument();
    expect(screen.getByText(/Daily fresh AI budget exhausted/)).toBeInTheDocument();
  });
});
