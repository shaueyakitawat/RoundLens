import { formatCredits, type AdvantageReversalVisualData } from "@/lib/formatting/evidence";
import type { ReplayLifecycle } from "@/lib/replay/stateMachine";
import type { DemoShowcaseItemDto, TeamDto, TimingMode } from "@/types/api";

export interface TeamPalette {
  key: "vanguard" | "citadel";
  accentHex: string;
  deepHex: string;
  softHex: string;
  tintHex: string;
  chipTone: "vanguard" | "citadel";
  dotClass: string;
  barClass: string;
  scorePillClass: string;
  aliveRowClass: string;
  avatarBadgeClass: string;
  roleTintClass: string;
}

const VANGUARD_PALETTE: TeamPalette = {
  key: "vanguard",
  accentHex: "#4776E6",
  deepHex: "#2D55B8",
  softHex: "#DAE5FF",
  tintHex: "#F1F5FF",
  chipTone: "vanguard",
  dotClass: "bg-[#4776E6] shadow-[0_0_0_3px_#DAE5FF]",
  barClass: "bg-gradient-to-r from-[#5E8AF0] to-[#3B68D6]",
  scorePillClass:
    "bg-gradient-to-b from-[#FFFFFF] to-[#EDF3FF] border-[#FFFFFF] text-[#244AA8]",
  aliveRowClass:
    "bg-gradient-to-br from-[#FFFFFF] via-[#F7FAFF] to-[#EAF1FF] border-white/90 shadow-[0_8px_18px_-10px_rgba(45,85,184,0.22),inset_0_2px_3px_rgba(255,255,255,0.95)]",
  avatarBadgeClass: "bg-[#DAE5FF] text-[#244AA8]",
  roleTintClass: "bg-[#E6EEFF] text-[#244AA8]",
};

const CITADEL_PALETTE: TeamPalette = {
  key: "citadel",
  accentHex: "#E96B87",
  deepHex: "#B53B59",
  softHex: "#F9DCE5",
  tintHex: "#FFF2F5",
  chipTone: "citadel",
  dotClass: "bg-[#E96B87] shadow-[0_0_0_3px_#F9DCE5]",
  barClass: "bg-gradient-to-r from-[#EE8099] to-[#D64E6E]",
  scorePillClass:
    "bg-gradient-to-b from-[#FFFFFF] to-[#FFF0F4] border-[#FFFFFF] text-[#A22B4A]",
  aliveRowClass:
    "bg-gradient-to-br from-[#FFFFFF] via-[#FFF8FA] to-[#FDEAF0] border-white/90 shadow-[0_8px_18px_-10px_rgba(181,59,89,0.2),inset_0_2px_3px_rgba(255,255,255,0.95)]",
  avatarBadgeClass: "bg-[#F9DCE5] text-[#A22B4A]",
  roleTintClass: "bg-[#FDE5EC] text-[#A22B4A]",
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
 * Converts advantage-reversal counts so every progression stage uses the recovering team's left-to-right orientation.
 * E.g. Citadel 5v3 peak becomes Recovering Vanguard: 3v5 (Deficit) -> 3v3 (Parity) -> 3v2 (Lead).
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

  return {
    recoveringTeamName: visual.disadvantagedTeamName,
    peakLeaderTeamName: visual.peakLeaderTeamName,
    peakLeaderStatement: `${visual.peakLeaderTeamName} ${visual.peakRatioLabel} lead`,
    stages: [
      {
        label: "Peak Deficit",
        sublabel: `${visual.disadvantagedTeamName} trailing`,
        countText: recoveringPeakLabel,
        tone: "deficit",
      },
      {
        label: "Parity Reached",
        sublabel: "Equal footing",
        countText: visual.parityCountLabel ?? "Even",
        tone: "parity",
      },
      {
        label: "Control Gained",
        sublabel: `${visual.disadvantagedTeamName} ahead`,
        countText: visual.transferCountLabel ?? "Won",
        tone: "control",
      },
    ],
  };
}

export function getLifecycleLabel(lifecycle: ReplayLifecycle): string {
  switch (lifecycle) {
    case "LOADING":
      return "Loading Round";
    case "READY":
      return "Pre-Round Ready";
    case "ROUND_ACTIVE":
      return "Active Playback";
    case "ROUND_COMPLETE":
      return "Round Settled";
    case "BUY_PHASE":
      return "Buy-Phase Review";
    case "MATCH_COMPLETE":
      return "Match Replay Complete";
    case "ERROR":
      return "Replay Error";
    default:
      return "Pre-Round Ready";
  }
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
    return "Clock N/A";
  }
  return `${elapsedSeconds.toFixed(1)}s`;
}

export function partitionShowcaseItems(
  items: DemoShowcaseItemDto[],
  defaultMatchId?: string | null
) {
  const exhibitionJumps = items.filter((item) => item.match_id === defaultMatchId);
  const standaloneScenarios = items.filter((item) => item.match_id !== defaultMatchId);
  return { exhibitionJumps, standaloneScenarios };
}
