import { fireEvent, screen } from "@testing-library/dom";
import { render, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TransparencyPanel } from "@/components/evaluation/TransparencyPanel";
import { ShowcaseGallery } from "@/components/explore/ShowcaseGallery";
import { SpectatorWorkspace } from "@/components/spectator/SpectatorWorkspace";
import {
  formatLatencyMs,
  formatMetricEntries,
  formatMetricPrimitive,
  formatProportionAsPercent,
  formatStatusEnum,
} from "@/lib/formatting/evaluation";
import {
  buildAdvantageReversalStages,
  getShowcasePresentation,
  resolveShowcaseContextLabel,
} from "@/lib/formatting/presentation";
import { createInitialReplayState, type ReplayMachineState } from "@/lib/replay/stateMachine";
import type { DemoConfigDto, EvaluationStatusDto, MatchDetailDto, MatchSummaryDto } from "@/types/api";

const mockPause = vi.fn();
const mockResume = vi.fn();
const mockJumpToShowcase = vi.fn();
const mockStartReplay = vi.fn();
const mockSeekToCursor = vi.fn();

let mockStateOverrides: Partial<ReplayMachineState> = {};

const MOCK_DEMO_CONFIG: DemoConfigDto = {
  is_synthetic: true,
  source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
  default_match_id: "match:EXH",
  default_map_id: "map:EXH",
  default_round_number: 1,
  playback_speeds: [1, 2, 4, 8],
  buy_phase_window_seconds: 30,
  supported_trigger_categories: ["ADVANTAGE_REVERSAL", "CLUTCH", "ECONOMY_UPSET"],
  evidence_limitations: [],
  showcase_scenarios: [
    {
      showcase_id: "EXH_R03_REV",
      title: "Advantage Reversal: 5v3 Overturned in 3.8s (2-1)",
      match_id: "match:EXH",
      map_id: "map:EXH",
      round_number: 3,
      round_id: "r:3",
      category_label: "CURATED_SYNTHETIC_SHOWCASE",
      is_synthetic: true,
    },
    {
      showcase_id: "SYNTH_NC_OUTCOME_ONLY",
      title: "Negative Control: Outcome-Only Upset (Eco Time Expiry, Zero Kills/Plants)",
      match_id: "match:OTHER",
      map_id: "map:OTHER",
      round_number: 6,
      round_id: "r:6",
      category_label: "CURATED_SYNTHETIC_SHOWCASE",
      is_synthetic: true,
    },
  ],
};

const MOCK_MATCHES: MatchSummaryDto[] = [
  {
    match_id: "match:EXH",
    dataset_id: "exh",
    display_name: "Vanguard vs Citadel — Haven",
    source_classification: "TRUSTED_SYNTHETIC_FIXTURE",
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    source_attribution: "Synthetic",
    is_synthetic: true,
    public_display_permitted: true,
    teams: [
      { team_id: "tA", name: "Vanguard", short_name: "VGD" },
      { team_id: "tB", name: "Citadel", short_name: "CTD" },
    ],
    maps: [{ map_id: "map:EXH", map_name: "Haven", round_count: 10 }],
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
];

const MOCK_DETAIL: MatchDetailDto = {
  match_id: "match:EXH",
  dataset_id: "exh",
  display_name: "Vanguard vs Citadel — Haven",
  source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
  source_attribution: "Synthetic",
  is_synthetic: true,
  teams: [
    { team_id: "tA", name: "Vanguard", short_name: "VGD" },
    { team_id: "tB", name: "Citadel", short_name: "CTD" },
  ],
  roster: [],
  maps: [{ map_id: "map:EXH", map_name: "Haven", round_count: 10 }],
  replay_config: {
    playback_speeds: [1, 2, 4, 8],
    buy_phase_window_seconds: 30,
    timing_note: "Simulated",
  },
};

const MOCK_EVAL: EvaluationStatusDto = {
  disclosure: "Synthetic engineering evaluation summary.",
  professional_data_permission_status: "BLOCKED_BY_PERMISSION",
  dimensions: [
    {
      dimension_id: "held_out_detector_evaluation",
      name: "Unseen Synthetic Operational Detector Evaluation",
      status: "SYNTHETIC_ENGINEERING_EVALUATION",
      denominator: 12,
      metrics: {
        tp: 6,
        tn: 5,
        evaluable_count: 11,
        indeterminate_state_agreement: {
          expected_indeterminate: 1,
          actual_indeterminate: 1,
          exact_indeterminate_matches: 1,
          indeterminate_agreement_rate: 1.0,
          evaluable_coverage: 0.9167,
        },
        human_review: "NOT_REVIEWED",
      },
      notes: "Frozen synthetic test suite.",
    },
    {
      dimension_id: "independent_claim_accuracy",
      name: "Exhaustive Atomic Claim & Separate Citation Audit",
      status: "AGENT_ASSISTED_CLAIM_AUDIT",
      denominator: 45,
      metrics: {
        audited_explanations: 11,
        supported_claims: 45,
        total_atomic_claims: 45,
        ai_over_all_detected_upsets: 0.9167,
        normal_silence_rate: 1.0,
      },
      notes: "All 11 deployable explanations audited.",
    },
    {
      dimension_id: "synthetic_explanation_experiment",
      name: "Synthetic Grounded AI Latency",
      status: "MEASURED_ON_SYNTHETIC_FIXTURES",
      denominator: 55,
      metrics: {
        warm_cache_median_ms: 3.796,
      },
      notes: "Local in-process benchmark.",
    },
    {
      dimension_id: "secondary_fan_research",
      name: "Secondary Community Problem Research",
      status: "COMPLETED",
      denominator: 8,
      metrics: {
        accessible_sources: 6,
        total_supplied_urls: 8,
        themes_identified: 5,
        product_tested: false,
      },
      notes: "Qualitative theme analysis only.",
    },
    {
      dimension_id: "fan_comprehension_study",
      name: "Primary Fan Comprehension Study",
      status: "NOT_CONDUCTED",
      denominator: 0,
      metrics: {
        human_participant_count: 0,
        mean_usefulness_rating: null,
      },
      notes: "No human participants enrolled.",
    },
  ],
};

function makeActiveState(): ReplayMachineState {
  return {
    ...createInitialReplayState(4, 30),
    lifecycle: "ROUND_ACTIVE",
    isPaused: false,
    matchId: "match:EXH",
    mapId: "map:EXH",
    roundNumber: 3,
    orderedRoundNumbers: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    totalCompetitiveEvents: 10,
  };
}

vi.mock("@/hooks/useReplaySession", () => ({
  useReplaySession: () => ({
    demoConfig: MOCK_DEMO_CONFIG,
    matches: MOCK_MATCHES,
    matchDetail: MOCK_DETAIL,
    navigation: {
      match_id: "match:EXH",
      map_id: "map:EXH",
      source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
      rounds: [1, 2, 3].map((r) => ({
        round_number: r,
        round_id: `r:${r}`,
        replay_available: true,
        is_complete: true,
        capabilities: MOCK_MATCHES[0].capabilities,
      })),
    },
    evaluation: MOCK_EVAL,
    evaluationError: null,
    isBackendWaking: false,
    state: {
      ...makeActiveState(),
      ...mockStateOverrides,
    },
    startReplay: mockStartReplay,
    pause: mockPause,
    resume: mockResume,
    setSpeed: vi.fn(),
    seekToCursor: mockSeekToCursor,
    restartRound: vi.fn(),
    restartReplay: vi.fn(),
    previousRound: vi.fn(),
    nextRound: vi.fn(),
    selectRound: vi.fn(),
    selectMatch: vi.fn(),
    jumpToShowcase: mockJumpToShowcase,
    retryCurrent: vi.fn(),
    retryExplanation: vi.fn(),
    retryEvaluation: vi.fn(),
    setEvidenceOpen: vi.fn(),
    highlightEvent: vi.fn(),
  }),
}));

describe("product design refinement & presentation contracts", () => {
  it("never synthesizes unverified parity or lead-transfer stages in buildAdvantageReversalStages", () => {
    const missingBoth = buildAdvantageReversalStages({
      disadvantagedTeamName: "Vanguard",
      peakLeaderTeamName: "Citadel",
      peakRatioLabel: "5v2",
      parityCountLabel: null,
      transferCountLabel: null,
      burstDurationSeconds: null,
      burstKillCount: null,
      resurrectionAssisted: false,
    });
    expect(missingBoth.stages).toHaveLength(1);
    expect(missingBoth.stages[0]).toMatchObject({
      label: "Peak deficit",
      countText: "2v5",
    });

    const missingTransferOnly = buildAdvantageReversalStages({
      disadvantagedTeamName: "Vanguard",
      peakLeaderTeamName: "Citadel",
      peakRatioLabel: "5v3",
      parityCountLabel: "3v3",
      transferCountLabel: null,
      burstDurationSeconds: 3.8,
      burstKillCount: 3,
      resurrectionAssisted: false,
    });
    expect(missingTransferOnly.stages.map((s) => s.countText)).toEqual(["3v5", "3v3"]);
  });

  it("formats proportions, latencies, enums, booleans, nulls, and nested metrics without [object Object]", () => {
    expect(formatProportionAsPercent(0.9167)).toBe("91.67%");
    expect(formatLatencyMs(3.796)).toBe("3.80 ms");
    expect(formatStatusEnum("NOT_CONDUCTED")).toBe("Not conducted");
    expect(formatStatusEnum("NOT_REVIEWED")).toBe("Independent review pending");
    expect(formatMetricPrimitive("product_tested", false)).toBe("Not yet tested with fans");
    expect(formatMetricPrimitive("mean_usefulness_rating", null)).toBe("Unavailable");
    expect(formatMetricPrimitive("state_mismatches", 0)).toBe("0");

    const entries = formatMetricEntries(MOCK_EVAL.dimensions[0].metrics);
    const nested = entries.find((e) => e.key === "indeterminate_state_agreement");
    expect(nested?.nestedRows?.find((r) => r.key === "evaluable_coverage")?.valueText).toBe(
      "91.67%"
    );

    const { container } = render(
      <TransparencyPanel
        demoConfig={MOCK_DEMO_CONFIG}
        evaluation={MOCK_EVAL}
        onRefresh={() => {}}
      />
    );
    expect(container.textContent).not.toContain("[object Object]");
    expect(screen.getByText(/12 of 12 cases/)).toBeInTheDocument();
    expect(screen.getByText(/45 of 45 claims/)).toBeInTheDocument();
    expect(screen.getByText(/3\.80 ms warm local ASGI median/)).toBeInTheDocument();
    expect(screen.getAllByText(/Not yet tested with fans/).length).toBeGreaterThan(0);
  });

  it("navigates between Watch, Explore, and How it works, pauses on exit, mounts one feed, and puts transport above rosters", () => {
    mockPause.mockClear();
    mockResume.mockClear();
    mockJumpToShowcase.mockClear();

    const { container } = render(<SpectatorWorkspace />);

    // Default Watch landing starts in Professional reviews; switch to Interactive replay to inspect synthetic replay layout
    fireEvent.click(
      within(screen.getByRole("group", { name: "Spectator watch mode" })).getByRole("button", {
        name: "Interactive replay",
      })
    );

    // Single feed instance mounted & Replay transport rendered cleanly before rosters
    expect(container.querySelectorAll('[aria-label="Objective status and round events"]')).toHaveLength(
      1
    );
    const transportEl = screen.getByLabelText("Replay controls and round navigation");
    const teamsEl = screen.getByLabelText("Team states and starting loadouts");
    expect(
      Boolean(transportEl.compareDocumentPosition(teamsEl) & Node.DOCUMENT_POSITION_FOLLOWING)
    ).toBe(true);

    // Navigating to Explore pauses active Watch session
    fireEvent.click(screen.getByRole("button", { name: "Explore" }));
    expect(mockPause).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("heading", { name: "Explore key rounds" })).toBeInTheDocument();
    expect(screen.getByText("The 5v3 comeback")).toBeInTheDocument();
    expect(screen.getByText("When evidence is insufficient")).toBeInTheDocument();

    // Selecting showcase calls jumpToShowcase and returns directly to Watch without auto-resuming
    fireEvent.click(screen.getAllByRole("button", { name: /Watch round/i })[0]);
    expect(mockJumpToShowcase).toHaveBeenCalledWith(MOCK_DEMO_CONFIG.showcase_scenarios[0]);
    expect(screen.getByLabelText("Match scoreboard and playback status")).toBeInTheDocument();
    expect(mockResume).not.toHaveBeenCalled();

    // Navigating to How it works shows evaluation narrative without losing replay mount
    const nav = screen.getByLabelText("Primary navigation");
    fireEvent.click(nav.querySelectorAll("button")[2]!);
    expect(screen.getByRole("heading", { name: "How RoundLens works" })).toBeInTheDocument();
  });

  it("renders human-friendly showcase copy on Explore without technical Negative Control titles and resolves map context from API matches", () => {
    const onSelect = vi.fn();
    const extraMatches: MatchSummaryDto[] = [
      ...MOCK_MATCHES,
      {
        ...MOCK_MATCHES[0],
        match_id: "match:SYNTH_4A_ECO_UPSET",
        maps: [{ map_id: "map:val:synth-4a-eco", map_name: "Haven", round_count: 1 }],
      },
      {
        ...MOCK_MATCHES[0],
        match_id: "match:SYNTH_4A_NC_NORMAL",
        maps: [{ map_id: "map:val:synth-4a-normal", map_name: "Ascent", round_count: 1 }],
      },
      {
        ...MOCK_MATCHES[0],
        match_id: "match:OTHER",
        maps: [{ map_id: "map:OTHER", map_name: "Pearl", round_count: 1 }],
      },
    ];

    render(
      <ShowcaseGallery
        demoConfig={MOCK_DEMO_CONFIG}
        matches={extraMatches}
        onSelectShowcase={onSelect}
      />
    );
    expect(screen.getByRole("heading", { name: "The 5v3 comeback" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "When evidence is insufficient" })).toBeInTheDocument();
    expect(screen.getByText("Haven · Round 3")).toBeInTheDocument();
    expect(screen.getByText("Pearl · Round 6")).toBeInTheDocument();

    expect(
      resolveShowcaseContextLabel(
        { match_id: "match:SYNTH_4A_ECO_UPSET", map_id: "map:val:synth-4a-eco", round_number: 5 },
        extraMatches
      )
    ).toBe("Haven · Round 5");
    expect(
      resolveShowcaseContextLabel(
        { match_id: "match:SYNTH_4A_NC_NORMAL", map_id: "map:val:synth-4a-normal", round_number: 4 },
        extraMatches
      )
    ).toBe("Ascent · Round 4");
    const ecoPres = getShowcasePresentation(
      {
        showcase_id: "EXH_R02_ECO",
        title: "Economy Upset",
        match_id: "match:EXH",
        map_id: "map:EXH",
        round_number: 2,
        round_id: "r:2",
        category_label: "CURATED_SYNTHETIC_SHOWCASE",
        is_synthetic: true,
      },
      extraMatches
    );
    expect(ecoPres.subtitle).not.toMatch(/full rifle/i);
    expect(ecoPres.contextLabel).toBe("Haven · Round 2");
  });

  it("uses totalCompetitiveEvents bounds for ArrowRight/ArrowLeft seek and ignores interactive form/dialog targets", () => {
    window.history.replaceState(null, "", "#watch");
    mockSeekToCursor.mockClear();
    mockStartReplay.mockClear();
    mockStateOverrides = {
      isPaused: true,
      events: [],
      displayedCursor: 2,
      totalCompetitiveEvents: 10,
    };

    try {
      render(<SpectatorWorkspace />);
      fireEvent.click(
        within(screen.getByRole("group", { name: "Spectator watch mode" })).getByRole("button", {
          name: "Interactive replay",
        })
      );

      // Stepping forward works against totalCompetitiveEvents even when events slice isn't matching total
      fireEvent.keyDown(window, { code: "ArrowRight" });
      expect(mockSeekToCursor).toHaveBeenCalledWith(3);

      fireEvent.keyDown(window, { code: "ArrowLeft" });
      expect(mockSeekToCursor).toHaveBeenCalledWith(1);

      // Should not intercept input or select controls
      mockSeekToCursor.mockClear();
      const selectEl = screen.getByLabelText("Select replay");
      fireEvent.keyDown(selectEl, { code: "ArrowRight" });
      const sliderEl = screen.getByLabelText("Round timeline");
      fireEvent.keyDown(sliderEl, { code: "ArrowLeft" });
      expect(mockSeekToCursor).not.toHaveBeenCalled();

      // Should not intercept when dialog is target
      const dialogDiv = document.createElement("div");
      dialogDiv.setAttribute("role", "dialog");
      const innerBtn = document.createElement("span");
      dialogDiv.appendChild(innerBtn);
      document.body.appendChild(dialogDiv);
      fireEvent.keyDown(innerBtn, { code: "ArrowRight" });
      fireEvent.keyDown(innerBtn, { code: "Space" });
      expect(mockSeekToCursor).not.toHaveBeenCalled();
      expect(mockStartReplay).not.toHaveBeenCalled();
      dialogDiv.remove();
    } finally {
      mockStateOverrides = {};
    }
  });
});
