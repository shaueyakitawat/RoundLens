import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TransparencyPanel } from "@/components/evaluation/TransparencyPanel";
import { ShowcaseGallery } from "@/components/explore/ShowcaseGallery";
import { ProfessionalMatchReview } from "@/components/review/ProfessionalMatchReview";
import { ReviewInsightCard } from "@/components/review/ReviewInsightCard";
import { SpectatorWorkspace } from "@/components/spectator/SpectatorWorkspace";
import type { UseReplaySessionResult } from "@/hooks/useReplaySession";
import {
  isQualifyingKeyReviewRound,
  type UseRoundReviewResult,
} from "@/hooks/useRoundReview";
import { roundLensApi } from "@/lib/api/client";
import { extractClutchVisual, extractEconomyUpsetVisual } from "@/lib/formatting/evidence";
import { createInitialReplayState } from "@/lib/replay/stateMachine";
import type {
  CapabilitySummaryDto,
  DemoConfigDto,
  EvaluationStatusDto,
  MatchSummaryDto,
  RoundReviewMapDetailDto,
  RoundReviewMatchSummaryDto,
  RoundReviewRoundDto,
} from "@/types/api";

const PRO_CAPABILITIES: CapabilitySummaryDto = {
  ordered_kills: "MISSING",
  reliable_player_identities: "VERIFIED",
  reliable_alive_states: "MISSING",
  reliable_timestamps: "MISSING",
  starting_team_equipment_values: "VERIFIED",
  individual_loadouts: "MISSING",
  kill_weapons: "MISSING",
  objective_events: "PARTIAL",
  resurrection_handling: "NOT_EVALUATED",
  temporary_life_state_handling: "NOT_EVALUATED",
  verified_round_outcomes: "VERIFIED",
};

const PRO_TEAMS = [
  { team_id: "team:vctref:120", name: "100 Thieves", short_name: "100T" },
  { team_id: "team:vctref:11058", name: "G2 Esports", short_name: "G2" },
];

const PRO_ROSTER = [
  { player_id: "p:asuna", team_id: "team:vctref:120", display_name: "Asuna", agent_name: "Raze" },
  { player_id: "p:eeiu", team_id: "team:vctref:120", display_name: "eeiu", agent_name: "Sova" },
  { player_id: "p:cryo", team_id: "team:vctref:120", display_name: "Cryocells", agent_name: "Jett" },
  { player_id: "p:bang", team_id: "team:vctref:120", display_name: "bang", agent_name: "Omen" },
  { player_id: "p:boostio", team_id: "team:vctref:120", display_name: "Boostio", agent_name: "Killjoy" },
  { player_id: "p:valyn", team_id: "team:vctref:11058", display_name: "valyn", agent_name: "Omen" },
  { player_id: "p:leaf", team_id: "team:vctref:11058", display_name: "leaf", agent_name: "Killjoy" },
  { player_id: "p:trent", team_id: "team:vctref:11058", display_name: "trent", agent_name: "Sova" },
  { player_id: "p:jonahp", team_id: "team:vctref:11058", display_name: "JonahP", agent_name: "KAY/O" },
  { player_id: "p:icy", team_id: "team:vctref:11058", display_name: "icy", agent_name: "Jett" },
];

const PRO_MATCH_SUMMARY: RoundReviewMatchSummaryDto = {
  match_id: "match:vctref:754730",
  dataset_id: "vct_reference_754730_283266",
  display_name: "100 Thieves vs G2 Esports — Ascent (Valorant Champions 2026 Upper Quarterfinals)",
  review_mode: "COMPLETED_ROUND_REVIEW",
  chronological_replay_available: false,
  external_llm_permitted: false,
  is_synthetic: false,
  source_classification: "VCT_REFERENCE_ROUND_LEVEL",
  source_label: "HISTORICAL PRO MATCH REVIEW — VCT REFERENCE (NO INTRA-ROUND REPLAY)",
  source_attribution:
    "Data sourced from VCT Reference (vct-reference.com) and Riot Games Legal Jibber Jabber informational community guidelines.",
  terms_url: "https://vct-reference.com/terms",
  prohibited_uses: [
    "No betting, gambling, fantasy wagering, or financial advice.",
    "No external LLM/AI transmission without explicit upstream owner authorization.",
    "No implied Riot Games endorsement or affiliation.",
  ],
  tournament_name: "Valorant Champions 2026 Upper Quarterfinals",
  match_date: "2026-09-21",
  teams: PRO_TEAMS,
  maps: [{ map_id: "map:vctref:283266", map_name: "Ascent", round_count: 24 }],
  supported_triggers: ["CLUTCH", "ECONOMY_UPSET"],
  unevaluable_triggers: ["ADVANTAGE_REVERSAL"],
  featured_round_number: 14,
  featured_round_reason: "Combined clutch and economy upset supported by source records",
  upset_round_count: 4,
  triggers_present: ["CLUTCH", "ECONOMY_UPSET"],
  capabilities: PRO_CAPABILITIES,
  explicit_clutch_events: "VERIFIED",
};

const ROUND_1_INDETERMINATE: RoundReviewRoundDto = {
  round_number: 1,
  round_id: "round:vctref:1",
  replay_available: false,
  is_complete: true,
  attacking_team_id: "team:vctref:120",
  defending_team_id: "team:vctref:11058",
  winner_team_id: "team:vctref:11058",
  ending_reason: "ELIMINATION",
  score_before: { "team:vctref:120": 0, "team:vctref:11058": 0 },
  score_after: { "team:vctref:120": 0, "team:vctref:11058": 1 },
  team_equipment: [
    {
      team_id: "team:vctref:120",
      equipment_value: 4000,
      valuation_method: "SOURCE_LOADOUT_VALUE",
    },
    {
      team_id: "team:vctref:11058",
      equipment_value: 3900,
      valuation_method: "SOURCE_LOADOUT_VALUE",
    },
  ],
  source_bank_totals: { "team:vctref:120": 500, "team:vctref:11058": 600 },
  round_classification: "INDETERMINATE",
  primary_trigger: null,
  additional_triggers: [],
  insight_quality: "OUTCOME_ONLY",
  contextual_facts: [
    {
      fact_id: "fact:r1:eq",
      fact_type: "EQUIPMENT_DISPARITY",
      relevance_category: "EQUIPMENT_WEAPON",
      evidence_status: "OBSERVED",
      derivation_method: "source_loadout_comparison",
      subject_team_id: "team:vctref:11058",
      subject_player_id: null,
      payload: {
        fact_type: "EQUIPMENT_DISPARITY",
        winning_team_id: "team:vctref:11058",
        losing_team_id: "team:vctref:120",
        winner_equipment_value: 3900,
        loser_equipment_value: 4000,
        equipment_ratio: 0.975,
        equipment_value_difference: 100,
        valuation_method: "SOURCE_LOADOUT_VALUE",
        utility_excluded: false,
        winner_starting_weapons: [],
        loser_starting_weapons: [],
        damaged_armor_uncertainty: false,
      },
      supporting_event_ids: [],
      supporting_state_ids: [],
      limitations: [],
    },
  ],
  delivery_status: "ABSTAINED",
  generation_source: "NONE",
  headline: "G2 Esports won Round 1",
  explanation: "No qualifying clutch or economy upset was identified in the available records.",
  supporting_fact_ids: ["fact:r1:eq"],
  model_identifier: null,
  uncertainty_notice: "Intra-round advantage reversals cannot be assessed with this dataset.",
  limitations: ["Event-by-event kill timestamps are not in VCT Reference round-level tables."],
};

const ROUND_6_ECO: RoundReviewRoundDto = {
  ...ROUND_1_INDETERMINATE,
  round_number: 6,
  round_id: "round:vctref:6",
  winner_team_id: "team:vctref:11058",
  score_before: { "team:vctref:120": 4, "team:vctref:11058": 1 },
  score_after: { "team:vctref:120": 4, "team:vctref:11058": 2 },
  round_classification: "UPSET",
  primary_trigger: "ECONOMY_UPSET",
  additional_triggers: [],
  insight_quality: "MEANINGFUL_INSIGHT",
  delivery_status: "READY",
  generation_source: "DETERMINISTIC_SUMMARY",
  headline: "G2 Esports won Round 6 on a lower-credit buy",
  explanation: "G2 Esports overcame a 9,200-vs-19,400 source loadout deficit to claim Round 6.",
  supporting_fact_ids: ["fact:r6:eq"],
  contextual_facts: [
    {
      fact_id: "fact:r6:eq",
      fact_type: "EQUIPMENT_DISPARITY",
      relevance_category: "EQUIPMENT_WEAPON",
      evidence_status: "OBSERVED",
      derivation_method: "source_loadout_comparison",
      subject_team_id: "team:vctref:11058",
      subject_player_id: null,
      payload: {
        fact_type: "EQUIPMENT_DISPARITY",
        winning_team_id: "team:vctref:11058",
        losing_team_id: "team:vctref:120",
        winner_equipment_value: 9200,
        loser_equipment_value: 19400,
        equipment_ratio: 0.474,
        equipment_value_difference: 10200,
        valuation_method: "SOURCE_LOADOUT_VALUE",
        utility_excluded: false,
        winner_starting_weapons: [],
        loser_starting_weapons: [],
        damaged_armor_uncertainty: false,
      },
      supporting_event_ids: [],
      supporting_state_ids: [],
      limitations: [],
    },
  ],
};

const ROUND_12_CLUTCH: RoundReviewRoundDto = {
  ...ROUND_1_INDETERMINATE,
  round_number: 12,
  round_id: "round:vctref:12",
  winner_team_id: "team:vctref:120",
  score_before: { "team:vctref:120": 6, "team:vctref:11058": 5 },
  score_after: { "team:vctref:120": 7, "team:vctref:11058": 5 },
  round_classification: "UPSET",
  primary_trigger: "CLUTCH",
  additional_triggers: [],
  insight_quality: "MEANINGFUL_INSIGHT",
  delivery_status: "READY",
  generation_source: "DETERMINISTIC_SUMMARY",
  headline: "100 Thieves closed the half with an Asuna clutch in Round 12",
  explanation: "Asuna secured a recorded 1v2 clutch in Round 12.",
  supporting_fact_ids: ["fact:r12:cl"],
  contextual_facts: [
    {
      fact_id: "fact:r12:cl",
      fact_type: "CLUTCH_PERFORMANCE",
      relevance_category: "INDIVIDUAL_CONTRIBUTION",
      evidence_status: "OBSERVED",
      derivation_method: "explicit_source_clutch_notable",
      subject_team_id: "team:vctref:120",
      subject_player_id: "p:asuna",
      payload: {
        fact_type: "CLUTCH_PERFORMANCE",
        clutch_player_id: "p:asuna",
        winning_team_id: "team:vctref:120",
        losing_team_id: "team:vctref:11058",
        opponent_count: 2,
        initial_opponent_count: 2,
        remaining_opponent_ids: [],
        clutch_category: "1v2",
        starting_objective_state: "UNKNOWN",
        subsequent_clutch_player_kills: 0,
        objective_interaction_count: 0,
        ending_reason: "ELIMINATION",
      },
      supporting_event_ids: [],
      supporting_state_ids: [],
      limitations: ["Event timestamps missing"],
    },
  ],
};

const ROUND_14_COMBINED: RoundReviewRoundDto = {
  round_number: 14,
  round_id: "round:vctref:14",
  replay_available: false,
  is_complete: true,
  attacking_team_id: "team:vctref:11058",
  defending_team_id: "team:vctref:120",
  winner_team_id: "team:vctref:120",
  ending_reason: "DEFUSED",
  score_before: { "team:vctref:120": 7, "team:vctref:11058": 6 },
  score_after: { "team:vctref:120": 8, "team:vctref:11058": 6 },
  team_equipment: [
    {
      team_id: "team:vctref:120",
      equipment_value: 1550,
      valuation_method: "SOURCE_LOADOUT_VALUE",
    },
    {
      team_id: "team:vctref:11058",
      equipment_value: 15450,
      valuation_method: "SOURCE_LOADOUT_VALUE",
    },
  ],
  source_bank_totals: { "team:vctref:120": 3250, "team:vctref:11058": 8400 },
  round_classification: "UPSET",
  primary_trigger: "CLUTCH",
  additional_triggers: ["ECONOMY_UPSET"],
  insight_quality: "MEANINGFUL_INSIGHT",
  contextual_facts: [
    {
      fact_id: "fact:r14:cl",
      fact_type: "CLUTCH_PERFORMANCE",
      relevance_category: "INDIVIDUAL_CONTRIBUTION",
      evidence_status: "OBSERVED",
      derivation_method: "explicit_source_clutch_notable",
      subject_team_id: "team:vctref:120",
      subject_player_id: "p:asuna",
      payload: {
        fact_type: "CLUTCH_PERFORMANCE",
        clutch_player_id: "p:asuna",
        winning_team_id: "team:vctref:120",
        losing_team_id: "team:vctref:11058",
        opponent_count: 1,
        initial_opponent_count: 1,
        remaining_opponent_ids: [],
        clutch_category: "1v1",
        starting_objective_state: "UNKNOWN",
        subsequent_clutch_player_kills: 0,
        objective_interaction_count: 0,
        ending_reason: "DEFUSED",
      },
      supporting_event_ids: [],
      supporting_state_ids: [],
      limitations: ["Event timestamps missing"],
    },
    {
      fact_id: "fact:r14:eq",
      fact_type: "EQUIPMENT_DISPARITY",
      relevance_category: "EQUIPMENT_WEAPON",
      evidence_status: "OBSERVED",
      derivation_method: "source_loadout_comparison",
      subject_team_id: "team:vctref:120",
      subject_player_id: null,
      payload: {
        fact_type: "EQUIPMENT_DISPARITY",
        winning_team_id: "team:vctref:120",
        losing_team_id: "team:vctref:11058",
        winner_equipment_value: 1550,
        loser_equipment_value: 15450,
        equipment_ratio: 0.1,
        equipment_value_difference: 13900,
        valuation_method: "SOURCE_LOADOUT_VALUE",
        utility_excluded: false,
        winner_starting_weapons: [],
        loser_starting_weapons: [],
        damaged_armor_uncertainty: false,
      },
      supporting_event_ids: [],
      supporting_state_ids: [],
      limitations: [],
    },
  ],
  delivery_status: "READY",
  generation_source: "DETERMINISTIC_SUMMARY",
  headline: "Asuna clutched a 1,550-credit anti-eco upset in Round 14",
  explanation:
    "100 Thieves overcame a 1,550-vs-15,450 loadout deficit as Asuna converted a recorded 1v1 clutch.",
  supporting_fact_ids: ["fact:r14:cl", "fact:r14:eq"],
  model_identifier: null,
  uncertainty_notice: "Intra-round advantage reversals cannot be assessed with this dataset.",
  limitations: [
    "No synthetic weapon/armor estimation applied; source loadout_value comes from VCT Reference.",
  ],
};

const ROUND_15_ECO: RoundReviewRoundDto = {
  ...ROUND_6_ECO,
  round_number: 15,
  round_id: "round:vctref:15",
  winner_team_id: "team:vctref:120",
  score_before: { "team:vctref:120": 8, "team:vctref:11058": 6 },
  score_after: { "team:vctref:120": 9, "team:vctref:11058": 6 },
  headline: "100 Thieves extended the lead with an Economy Upset in Round 15",
};

const PRO_MAP_DETAIL: RoundReviewMapDetailDto = {
  match_id: PRO_MATCH_SUMMARY.match_id,
  map_id: "map:vctref:283266",
  map_name: "Ascent",
  dataset_id: PRO_MATCH_SUMMARY.dataset_id,
  display_name: PRO_MATCH_SUMMARY.display_name,
  review_mode: "COMPLETED_ROUND_REVIEW",
  chronological_replay_available: false,
  external_llm_permitted: false,
  is_synthetic: false,
  source_classification: PRO_MATCH_SUMMARY.source_classification,
  source_label: PRO_MATCH_SUMMARY.source_label,
  source_attribution: PRO_MATCH_SUMMARY.source_attribution,
  terms_url: PRO_MATCH_SUMMARY.terms_url,
  prohibited_uses: PRO_MATCH_SUMMARY.prohibited_uses,
  tournament_name: PRO_MATCH_SUMMARY.tournament_name,
  match_date: PRO_MATCH_SUMMARY.match_date,
  final_score: { "team:vctref:120": 11, "team:vctref:11058": 13 },
  winner_team_id: "team:vctref:11058",
  teams: PRO_TEAMS,
  roster: PRO_ROSTER,
  supported_triggers: ["CLUTCH", "ECONOMY_UPSET"],
  unevaluable_triggers: ["ADVANTAGE_REVERSAL"],
  featured_round_number: 14,
  featured_round_reason: "Combined clutch and economy upset supported by source records",
  upset_round_count: 4,
  triggers_present: ["CLUTCH", "ECONOMY_UPSET"],
  rounds: [ROUND_1_INDETERMINATE, ROUND_6_ECO, ROUND_12_CLUTCH, ROUND_14_COMBINED, ROUND_15_ECO],
};

const MOCK_SYN_MATCHES: MatchSummaryDto[] = [
  {
    match_id: "match:SYNTH_01_CLUTCH_REV",
    dataset_id: "SYNTH_01",
    display_name: "Valorant Falcons vs Valorant Wolves",
    is_synthetic: true,
    source_classification: "SYNTHETIC_FIXTURE",
    source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
    source_attribution: "Author-created synthetic fixture.",
    public_display_permitted: true,
    tournament_name: "Synthetic Showcase",
    teams: [
      { team_id: "team:A", name: "Valorant Falcons", short_name: "VFL" },
      { team_id: "team:B", name: "Valorant Wolves", short_name: "VWL" },
    ],
    maps: [{ map_id: "map:SYNTH_01", map_name: "Ascent", round_count: 1 }],
    capabilities: PRO_CAPABILITIES,
  },
];

const MOCK_DEMO_CONFIG: DemoConfigDto = {
  is_synthetic: true,
  source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
  default_match_id: MOCK_SYN_MATCHES[0].match_id,
  default_map_id: "map:SYNTH_01",
  default_round_number: 1,
  playback_speeds: [1, 2, 4, 8],
  buy_phase_window_seconds: 30,
  supported_trigger_categories: ["ADVANTAGE_REVERSAL", "CLUTCH", "ECONOMY_UPSET"],
  evidence_limitations: ["Synthetic demonstration fixtures."],
  showcase_scenarios: [
    {
      showcase_id: "SHOWCASE_CLUTCH",
      title: "The 5v3 comeback",
      match_id: "match:SYNTH_01_CLUTCH_REV",
      map_id: "map:SYNTH_01",
      round_number: 1,
      round_id: "round:1",
      category_label: "CLUTCH",
      is_synthetic: true,
    },
  ],
};

const MOCK_EVAL: EvaluationStatusDto = {
  disclosure: "Deterministic benchmark metrics apply solely to permitted synthetic fixtures.",
  professional_data_permission_status: "UNRESOLVED",
  dimensions: [
    {
      dimension_id: "detector_validation",
      name: "Detector classification agreement",
      status: "MEASURED",
      denominator: 12,
      metrics: { agreement_rate: 1.0, agreeing_cases: 12, total_cases: 12 },
      notes: "12 of 12 synthetic cases agreed.",
    },
  ],
};

function makeReviewHookResult(overrides: Partial<UseRoundReviewResult> = {}): UseRoundReviewResult {
  const selectedRoundNumber = overrides.selectedRoundNumber ?? 14;
  const selectedRound =
    PRO_MAP_DETAIL.rounds.find((r) => r.round_number === selectedRoundNumber) ?? ROUND_14_COMBINED;
  return {
    status: "ready",
    matches: [PRO_MATCH_SUMMARY],
    selectedMatchId: PRO_MATCH_SUMMARY.match_id,
    selectedMapId: PRO_MAP_DETAIL.map_id,
    mapDetail: PRO_MAP_DETAIL,
    selectedRound,
    selectedRoundNumber,
    roundFilter: "all",
    visibleRounds: PRO_MAP_DETAIL.rounds,
    isEvidenceOpen: false,
    error: null,
    selectMatch: vi.fn(),
    selectRound: vi.fn(),
    previousRound: vi.fn(),
    nextRound: vi.fn(),
    setRoundFilter: vi.fn(),
    setEvidenceOpen: vi.fn(),
    retry: vi.fn(),
    ...overrides,
  };
}

function makeReplayHookResult(): UseReplaySessionResult {
  return {
    state: {
      ...createInitialReplayState(4, 30),
      lifecycle: "ROUND_COMPLETE",
      matchId: MOCK_SYN_MATCHES[0].match_id,
      mapId: "map:SYNTH_01",
      roundNumber: 1,
      orderedRoundNumbers: [1],
    },
    demoConfig: MOCK_DEMO_CONFIG,
    matches: MOCK_SYN_MATCHES,
    matchDetail: null,
    navigation: null,
    evaluation: MOCK_EVAL,
    evaluationError: null,
    isBackendWaking: false,
    startReplay: vi.fn(),
    pause: vi.fn(),
    resume: vi.fn(),
    setSpeed: vi.fn(),
    seekToCursor: vi.fn(async () => {}),
    restartRound: vi.fn(),
    restartReplay: vi.fn(),
    previousRound: vi.fn(),
    nextRound: vi.fn(),
    selectRound: vi.fn(),
    selectMatch: vi.fn(),
    jumpToShowcase: vi.fn(),
    retryCurrent: vi.fn(),
    retryExplanation: vi.fn(),
    retryEvaluation: vi.fn(),
    setEvidenceOpen: vi.fn(),
    highlightEvent: vi.fn(),
  };
}

const mockUseReplaySession = vi.fn(makeReplayHookResult);
const mockUseRoundReview = vi.fn(() => makeReviewHookResult());

vi.mock("@/hooks/useReplaySession", () => ({
  useReplaySession: () => mockUseReplaySession(),
}));

vi.mock("@/hooks/useRoundReview", async () => {
  const actual = await vi.importActual<typeof import("@/hooks/useRoundReview")>(
    "@/hooks/useRoundReview"
  );
  return {
    ...actual,
    useRoundReview: () => mockUseRoundReview(),
  };
});

describe("professional round review integration", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    mockUseRoundReview.mockReset();
    mockUseRoundReview.mockImplementation(() => makeReviewHookResult());
    mockUseReplaySession.mockReset();
    mockUseReplaySession.mockImplementation(makeReplayHookResult);
    window.history.replaceState(null, "", "#watch");
  });

  it("calls VCT Reference completed-round endpoints cleanly from roundLensApi", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify([PRO_MATCH_SUMMARY]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(PRO_MAP_DETAIL), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    const matches = await roundLensApi.getRoundReviewMatches();
    expect(matches).toHaveLength(1);
    expect(matches[0].review_mode).toBe("COMPLETED_ROUND_REVIEW");

    const detail = await roundLensApi.getRoundReviewMapDetail(
      "match:vctref:754730",
      "map:vctref:283266"
    );
    expect(detail.map_name).toBe("Ascent");
    expect(fetchMock.mock.calls[0][0]).toContain("/api/v1/round-review/matches");
    expect(fetchMock.mock.calls[1][0]).toContain(
      "/api/v1/round-review/matches/match%3Avctref%3A754730/maps/map%3Avctref%3A283266"
    );
  });

  it("suppresses clutch kill assumptions for explicit_source_clutch_notable and preserves SOURCE_LOADOUT_VALUE", () => {
    const clVisual = extractClutchVisual(ROUND_14_COMBINED.contextual_facts, PRO_TEAMS, PRO_ROSTER);
    expect(clVisual?.isExplicitSourceNotable).toBe(true);
    expect(clVisual?.clutchCategory).toBe("1v1");
    expect(clVisual?.playerName).toBe("Asuna");

    const eqVisual = extractEconomyUpsetVisual(ROUND_14_COMBINED.contextual_facts, PRO_TEAMS);
    expect(eqVisual?.valuationMethod).toBe("SOURCE_LOADOUT_VALUE");
    expect(eqVisual?.winnerEquipment).toBe(1550);
    expect(eqVisual?.loserEquipment).toBe(15450);

    expect(isQualifyingKeyReviewRound(ROUND_14_COMBINED)).toBe(true);
    expect(isQualifyingKeyReviewRound(ROUND_1_INDETERMINATE)).toBe(false);
  });

  it("opens Watch in Professional reviews without replay playback controls and displays R14 deterministic insight", () => {
    render(<SpectatorWorkspace />);

    expect(screen.getAllByText(/100 Thieves vs G2 Esports/).length).toBeGreaterThan(0);
    expect(screen.getByText(/11–13/)).toBeInTheDocument();
    expect(screen.getAllByText(/Ascent/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Valorant Champions 2026 Upper Quarterfinals/).length).toBeGreaterThan(
      0
    );

    // Must never fabricate live/replay transport or AI labels in Pro Review mode
    expect(screen.queryByRole("button", { name: "Start replay" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Play" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Round timeline")).not.toBeInTheDocument();
    expect(screen.queryByText(/AI-planned/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Gemini/i)).not.toBeInTheDocument();

    // R14 combined trigger & deterministic badge & loadout comparison
    expect(screen.getByText("Deterministic analysis")).toBeInTheDocument();
    expect(screen.getAllByText(/Economy upset/).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /Combined \(1\)/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Clutches \(2\)/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Economy upsets \(3\)/i })).toBeInTheDocument();
    expect(screen.getAllByText(/1,550/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/15,450/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/3,250 cr/).length).toBeGreaterThan(0);

    // Legal Jibber Jabber, attribution & no invented KDA/ACS on roster
    expect(screen.getAllByText(/Legal Jibber Jabber/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/No betting, gambling/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Asuna/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/\bKDA\b|\bACS\b|\bADR\b/)).not.toBeInTheDocument();
  });

  it("renders honest INDETERMINATE wording without claiming 'normal round'", () => {
    render(
      <ReviewInsightCard
        mapDetail={PRO_MAP_DETAIL}
        round={ROUND_1_INDETERMINATE}
        onOpenEvidence={vi.fn()}
      />
    );

    expect(
      screen.getByText("No qualifying clutch or economy upset was identified in the available records.")
    ).toBeInTheDocument();
    expect(
      screen.getByText("Intra-round advantage reversals cannot be assessed with this dataset.")
    ).toBeInTheDocument();
    expect(screen.getByText("Deterministic analysis")).toBeInTheDocument();
    expect(screen.queryByText(/normal round/i)).not.toBeInTheDocument();
  });

  it("opens Evidence drawer with verified aggregate facts and closes cleanly on Escape", () => {
    const onSetOpen = vi.fn();
    mockUseRoundReview.mockImplementation(() =>
      makeReviewHookResult({
        selectedRoundNumber: 14,
        isEvidenceOpen: true,
        setEvidenceOpen: onSetOpen,
      })
    );

    render(<SpectatorWorkspace />);

    const dialog = screen.getByRole("dialog", { name: /Verified round evidence record/i });
    expect(within(dialog).getAllByText(/SOURCE_LOADOUT_VALUE/).length).toBeGreaterThan(0);
    expect(within(dialog).getAllByText(/fact:r14:cl/).length).toBeGreaterThan(0);

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onSetOpen).toHaveBeenCalledWith(false);
  });

  it("separates Professional match moments from synthetic showcases on Explore and Two data modes on How it works", () => {
    const onSelectPro = vi.fn();
    const onSelectSyn = vi.fn();

    const { rerender } = render(
      <ShowcaseGallery
        demoConfig={MOCK_DEMO_CONFIG}
        matches={MOCK_SYN_MATCHES}
        roundReviewMapDetail={PRO_MAP_DETAIL}
        onSelectShowcase={onSelectSyn}
        onSelectProfessionalRound={onSelectPro}
      />
    );

    expect(screen.getByRole("heading", { name: "Professional match moments" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Synthetic AI showcase demonstrations" })
    ).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "Review round" })[0]);
    expect(onSelectPro).toHaveBeenCalledWith("match:vctref:754730", "map:vctref:283266", 14);

    rerender(
      <TransparencyPanel
        demoConfig={MOCK_DEMO_CONFIG}
        evaluation={MOCK_EVAL}
        roundReviewMatches={[PRO_MATCH_SUMMARY]}
        onRefresh={vi.fn()}
      />
    );
    expect(screen.getByRole("heading", { name: "Two data modes" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /Synthetic technical validation/i })
    ).toBeInTheDocument();
  });

  it("renders compact 3-step onboarding with 'Experience the AI-powered replay' and lets evaluators dismiss cleanly", () => {
    const replayHook = makeReplayHookResult();
    mockUseReplaySession.mockImplementation(() => replayHook);

    render(<SpectatorWorkspace />);

    expect(screen.getByText("Watch the round")).toBeInTheDocument();
    expect(screen.getByText("Understand the unexpected outcome")).toBeInTheDocument();
    expect(screen.getByText("Inspect the evidence")).toBeInTheDocument();
    expect(screen.getByText(/Featured: 100 Thieves vs G2 Esports · Ascent Round 14/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Experience the AI-powered replay/i }));
    expect(replayHook.jumpToShowcase).toHaveBeenCalledWith(MOCK_DEMO_CONFIG.showcase_scenarios[0]);
  });

  it("provides a clean fallback to Interactive replay and honest cold-start messaging when backend connects slowly", () => {
    const onSwitchToReplay = vi.fn();
    const slowLoading = makeReviewHookResult({
      status: "loading",
      isConnectingSlow: true,
      mapDetail: null,
      selectedRound: null,
    });
    const { rerender } = render(
      <ProfessionalMatchReview review={slowLoading} onSwitchToReplay={onSwitchToReplay} />
    );
    expect(screen.getByText("Connecting to the analysis engine…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry/i })).toBeInTheDocument();

    const emptyReview = makeReviewHookResult({
      status: "empty",
      matches: [],
      mapDetail: null,
      selectedRound: null,
    });

    rerender(<ProfessionalMatchReview review={emptyReview} onSwitchToReplay={onSwitchToReplay} />);
    fireEvent.click(screen.getByRole("button", { name: /Switch to Interactive replay/i }));
    expect(onSwitchToReplay).toHaveBeenCalledTimes(1);
  });
});
