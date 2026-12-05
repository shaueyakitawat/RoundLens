import { formatCredits, type AdvantageReversalVisualData } from "@/lib/formatting/evidence";
import type { ReplayLifecycle } from "@/lib/replay/stateMachine";
import type { DemoShowcaseItemDto, TeamDto, TimingMode } from "@/types/api";

export type AppDestination = "watch" | "explore" | "how-it-works";

export interface TeamPalette {
  key: "vanguard" | "citadel";
  accentHex: string;
  deepHex: string;
  softHex: string;
  dotClass: string;
  barClass: string;
  scorePillClass: string;
  aliveRowClass: string;
  avatarBadgeClass: string;
  roleTintClass: string;
}

const VANGUARD_PALETTE: TeamPalette = {
  key: "vanguard",
  accentHex: "#3159BF",
  deepHex: "#22439C",
  softHex: "#E3EAFF",
  dotClass: "bg-[#3159BF] shadow-[0_0_0_3px_#E3EAFF]",
  barClass: "bg-[#3159BF]",
  scorePillClass:
    "bg-gradient-to-b from-[#FFFFFF] to-[#E9EEFF] border-[#CEDBFF] text-[#22439C]",
  aliveRowClass: "bg-[#F8FAFF] border-[#D9E2FA]",
  avatarBadgeClass: "bg-[#E3EAFF] text-[#22439C]",
  roleTintClass: "bg-[#E3EAFF] text-[#22439C]",
};

const CITADEL_PALETTE: TeamPalette = {
  key: "citadel",
  accentHex: "#B74962",
  deepHex: "#96334B",
  softHex: "#FBE5E8",
  dotClass: "bg-[#B74962] shadow-[0_0_0_3px_#FBE5E8]",
  barClass: "bg-[#B74962]",
  scorePillClass:
    "bg-gradient-to-b from-[#FFFFFF] to-[#FCECEF] border-[#F4CCD3] text-[#96334B]",
  aliveRowClass: "bg-[#FFF9FA] border-[#F4D8DE]",
  avatarBadgeClass: "bg-[#FBE5E8] text-[#96334B]",
  roleTintClass: "bg-[#FBE5E8] text-[#96334B]",
};

/**
 * Stable semantic team palette derived strictly from team identity (never swapped on win/loss).
 */
export function getTeamPalette(
  team: Pick<TeamDto, "team_id" | "name" | "short_name"> | undefined,
  slotIndex = 0
): TeamPalette {
  const token = `${team?.name ?? ""} ${team?.short_name ?? ""} ${team?.team_id ?? ""}`.toLowerCase();
  if (token.includes("citadel") || token.includes("ctd") || token.includes("team_b")) {
    return CITADEL_PALETTE;
  }
  if (token.includes("vanguard") || token.includes("vgd") || token.includes("team_a")) {
    return VANGUARD_PALETTE;
  }
  return slotIndex === 0 ? VANGUARD_PALETTE : CITADEL_PALETTE;
}

export interface ReversalStage {
  label: string;
  sublabel: string;
  countText: string;
  tone: "deficit" | "parity" | "control";
}

export interface NormalizedReversalPresentation {
  recoveringTeamName: string;
  peakLeaderTeamName: string;
  peakLeaderStatement: string;
  stages: ReversalStage[];
}

/**
 * Converts verified advantage-reversal counts using consistent recovering-team orientation.
 * Only renders parity or lead-transfer stages when verified labels actually exist.
 */
export function buildAdvantageReversalStages(
  visual: AdvantageReversalVisualData
): NormalizedReversalPresentation {
  let recoveringPeakLabel = visual.peakRatioLabel;
  const parts = visual.peakRatioLabel.toLowerCase().split("v");
  if (parts.length === 2) {
    const left = Number.parseInt(parts[0], 10);
    const right = Number.parseInt(parts[1], 10);
    if (
      Number.isFinite(left) &&
      Number.isFinite(right) &&
      left > right &&
      visual.peakLeaderTeamName !== visual.disadvantagedTeamName
    ) {
      recoveringPeakLabel = `${right}v${left}`;
    }
  }

  const stages: ReversalStage[] = [
    {
      label: "Peak deficit",
      sublabel: `${visual.disadvantagedTeamName} trailing`,
      countText: recoveringPeakLabel,
      tone: "deficit",
    },
  ];

  if (visual.parityCountLabel) {
    stages.push({
      label: "Parity reached",
      sublabel: "Equal footing",
      countText: visual.parityCountLabel,
      tone: "parity",
    });
  }

  if (visual.transferCountLabel) {
    stages.push({
      label: "Lead taken",
      sublabel: `${visual.disadvantagedTeamName} ahead`,
      countText: visual.transferCountLabel,
      tone: "control",
    });
  }

  return {
    recoveringTeamName: visual.disadvantagedTeamName,
    peakLeaderTeamName: visual.peakLeaderTeamName,
    peakLeaderStatement: `${visual.peakLeaderTeamName} ${visual.peakRatioLabel} lead`,
    stages,
  };
}

export function getLifecycleLabel(lifecycle: ReplayLifecycle): string {
  switch (lifecycle) {
    case "LOADING":
      return "Loading round";
    case "READY":
      return "Ready to watch";
    case "ROUND_ACTIVE":
      return "Round in progress";
    case "ROUND_COMPLETE":
      return "Round complete";
    case "BUY_PHASE":
      return "Between rounds";
    case "MATCH_COMPLETE":
      return "Replay complete";
    case "ERROR":
      return "Replay error";
    default:
      return "Ready to watch";
  }
}

export function getTimingModeLabel(timingMode: TimingMode): string {
  return timingMode === "ORDER_BASED_SIMULATION"
    ? "Simulated order"
    : "Replay clock (capped)";
}

export function formatOptionalCredits(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "Unavailable";
  }
  return formatCredits(value);
}

export function formatEventTime(
  elapsedSeconds: number | null | undefined,
  sequenceIndex: number,
  timingMode: TimingMode
): string {
  if (timingMode === "ORDER_BASED_SIMULATION") {
    return `#${sequenceIndex}`;
  }
  if (elapsedSeconds === null || elapsedSeconds === undefined || !Number.isFinite(elapsedSeconds)) {
    return "Time unavailable";
  }
  return `${elapsedSeconds.toFixed(1)}s`;
}

export type ExploreCategoryKey = "all" | "comebacks" | "clutches" | "economy" | "limits";

export interface ShowcasePresentation {
  fanTitle: string;
  subtitle: string;
  categoryLabel: string;
  categoryKey: Exclude<ExploreCategoryKey, "all">;
  statLabel: string;
  contextLabel: string;
}

const SHOWCASE_CATALOG: Record<string, ShowcasePresentation> = {
  EXH_R02_ECO: {
    fanTitle: "Winning against the odds",
    subtitle: "Citadel closed the round with Sheriff sidearms against full rifle armor.",
    categoryLabel: "Economy upset",
    categoryKey: "economy",
    statLabel: "3.2k vs 14.3k credits",
    contextLabel: "Haven · Round 2",
  },
  EXH_R03_REV: {
    fanTitle: "The 5v3 comeback",
    subtitle: "Vanguard erased a two-player deficit with a 3.8-second elimination burst.",
    categoryLabel: "Advantage reversal",
    categoryKey: "comebacks",
    statLabel: "3v5 → 3v3 → 3v2",
    contextLabel: "Haven · Round 3",
  },
  EXH_R05_CLUTCH: {
    fanTitle: "The last-player clutch",
    subtitle: "Riven eliminated the final two opponents and defused the spike cleanly.",
    categoryLabel: "Clutch",
    categoryKey: "clutches",
    statLabel: "1v2 post-plant defuse",
    contextLabel: "Haven · Round 5",
  },
  EXH_R07_REVIVE: {
    fanTitle: "A second chance",
    subtitle: "A mid-round revival restored Citadel before five consecutive eliminations.",
    categoryLabel: "Resurrection swing",
    categoryKey: "comebacks",
    statLabel: "2v5 → 3v3 → 3v2",
    contextLabel: "Haven · Round 7",
  },
  EXH_R09_LIMITED: {
    fanTitle: "When the evidence is limited",
    subtitle: "Low-buy victory using order-based pacing because kill logs omit timestamps.",
    categoryLabel: "Limited evidence",
    categoryKey: "limits",
    statLabel: "Simulated order",
    contextLabel: "Haven · Round 9",
  },
  SYNTH_ADV_REV: {
    fanTitle: "Rapid burst turnaround",
    subtitle: "Independent fixture testing fast numerical parity restoration and lead flip.",
    categoryLabel: "Advantage reversal",
    categoryKey: "comebacks",
    statLabel: "5v3 overturned",
    contextLabel: "Ascent · Round 3",
  },
  SYNTH_CLUTCH_OBJ: {
    fanTitle: "Solo spike defuse clutch",
    subtitle: "Independent scenario validating 1v2 elimination plus completed objective.",
    categoryLabel: "Clutch",
    categoryKey: "clutches",
    statLabel: "1v2 defuse",
    contextLabel: "Bind · Round 7",
  },
  SYNTH_ECO_UPSET: {
    fanTitle: "Under-equipped detonation",
    subtitle: "Low-cost sidearm round decided by holding post-plant spike detonation.",
    categoryLabel: "Economy upset",
    categoryKey: "economy",
    statLabel: "Eco Sheriff win",
    contextLabel: "Split · Round 5",
  },
  SYNTH_NC_NORMAL: {
    fanTitle: "An ordinary round",
    subtitle: "RoundLens stays quiet when a standard round plays out as expected.",
    categoryLabel: "Quiet baseline",
    categoryKey: "limits",
    statLabel: "Stays silent",
    contextLabel: "Pearl · Round 4",
  },
  SYNTH_NC_OUTCOME_ONLY: {
    fanTitle: "When evidence is insufficient",
    subtitle: "RoundLens abstains rather than guessing when kills and spike plants are absent.",
    categoryLabel: "Safe abstention",
    categoryKey: "limits",
    statLabel: "Abstains cleanly",
    contextLabel: "Breeze · Round 6",
  },
  SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON: {
    fanTitle: "Partial weapon & timing logs",
    subtitle: "Handles missing clocks and unknown weapons honestly with clear limitations.",
    categoryLabel: "Limited evidence",
    categoryKey: "limits",
    statLabel: "Partial logs",
    contextLabel: "Lotus · Round 8",
  },
  SYNTH_NC_DEFUSE_ATTEMPT: {
    fanTitle: "Interrupted defuse attempt",
    subtitle: "Separates starting a defuse from actually finishing it before detonation.",
    categoryLabel: "Objective honesty",
    categoryKey: "limits",
    statLabel: "Attempt only",
    contextLabel: "Sunset · Round 10",
  },
  SYNTH_NC_RESURRECTION: {
    fanTitle: "Team-assisted comeback",
    subtitle: "Recognizes mid-round revival support instead of misclassifying as a solo clutch.",
    categoryLabel: "Resurrection swing",
    categoryKey: "comebacks",
    statLabel: "Revive-assisted",
    contextLabel: "Icebox · Round 11",
  },
};

export function getShowcasePresentation(item: DemoShowcaseItemDto): ShowcasePresentation {
  const mapped = SHOWCASE_CATALOG[item.showcase_id];
  if (mapped) {
    return mapped;
  }
  return {
    fanTitle: item.title,
    subtitle: `Completed synthetic example from Round ${item.round_number}.`,
    categoryLabel: item.category_label.toLowerCase().replaceAll("_", " "),
    categoryKey: "limits",
    statLabel: `Round ${item.round_number}`,
    contextLabel: `Round ${item.round_number}`,
  };
}

export function partitionShowcaseItems(
  items: DemoShowcaseItemDto[],
  defaultMatchId?: string | null
) {
  const exhibitionJumps = items.filter((item) => item.match_id === defaultMatchId);
  const standaloneScenarios = items.filter((item) => item.match_id !== defaultMatchId);
  return { exhibitionJumps, standaloneScenarios };
}
