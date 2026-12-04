import type {
  PublicContextualFactDto,
  TeamDto,
  PlayerDto,
} from "@/types/api";

export interface FormattedFactDetail {
  factId: string;
  title: string;
  summary: string;
  metrics: Array<{ label: string; value: string }>;
}

export interface AdvantageReversalVisualData {
  leaderTeamName: string;
  peakRatioLabel: string;
  parityCountLabel: string | null;
  transferCountLabel: string | null;
  burstDurationSeconds: number | null;
  burstKillCount: number | null;
}

export interface ClutchVisualData {
  playerName: string;
  teamName: string;
  defeatedLabel: string;
  killsInClutch: number | null;
  objectiveCompleted: boolean;
  resurrectionNote: boolean;
}

export interface EconomyUpsetVisualData {
  winnerTeamName: string;
  loserTeamName: string;
  winnerEquipment: number;
  loserEquipment: number;
  ratioValue: number | null;
  disparityValue: number | null;
}

const FACT_TITLES: Record<string, string> = {
  OPENING_KILL: "Opening Duel",
  ADVANTAGE_PEAK: "Peak Numerical Advantage",
  PARITY_RESTORED: "Numerical Parity Restored",
  ADVANTAGE_TRANSFERRED: "Lead Reversed",
  OBJECTIVE_WIN_AGAINST_NUMBERS: "Objective Win Against Numbers",
  UNANSWERED_ELIMINATION_SEQUENCE: "Unanswered Elimination Sequence",
  PLAYER_MULTI_KILL: "Multi-Kill Impact",
  CLUTCH_PERFORMANCE: "Clutch Sequence",
  EQUIPMENT_DISPARITY: "Starting Equipment Disparity",
  UNDER_EQUIPPED_KILL_WEAPONS: "Lower-Cost Kill Weapons",
  OBSERVED_WEAPON_CHANGE: "Weapon Upgrade Observed",
  SPIKE_PLANT_CONTEXT: "Spike Plant Context",
  OBJECTIVE_RESOLUTION: "Objective Resolution",
  RESURRECTION_IMPACT: "Resurrection Swing",
  TEMPORARY_DOWNED_STATE: "Temporary Downed State",
};

function teamName(teams: TeamDto[], teamId: unknown): string {
  if (typeof teamId !== "string" || !teamId) return "Unknown team";
  const found = teams.find((t) => t.team_id === teamId);
  return found?.name ?? teamId;
}

function playerName(players: PlayerDto[], playerId: unknown): string {
  if (typeof playerId !== "string" || !playerId) return "Unknown player";
  const found = players.find((p) => p.player_id === playerId);
  return found?.display_name ?? playerId;
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function asBoolean(value: unknown): boolean | null {
  return typeof value === "boolean" ? value : null;
}

export function formatContextualFact(
  fact: PublicContextualFactDto,
  teams: TeamDto[],
  players: PlayerDto[]
): FormattedFactDetail {
  const title = FACT_TITLES[fact.fact_type] ?? `Verified Fact (${fact.fact_type})`;
  const p = fact.payload;
  const metrics: Array<{ label: string; value: string }> = [];

  switch (fact.fact_type) {
    case "OPENING_KILL": {
      const killer = playerName(players, p.killer_id);
      const victim = playerName(players, p.victim_id);
      const weapon = asString(p.weapon_name);
      const t = asNumber(p.elapsed_seconds);
      if (weapon) metrics.push({ label: "Weapon", value: weapon });
      if (t !== null) metrics.push({ label: "Time", value: `${t.toFixed(1)}s` });
      return {
        factId: fact.fact_id,
        title,
        summary: `${killer} eliminated ${victim}${weapon ? ` with ${weapon}` : ""}.`,
        metrics,
      };
    }

    case "ADVANTAGE_PEAK": {
      const leader = teamName(teams, p.leader_team_id);
      const lCount = asNumber(p.leader_alive_count);
      const oCount = asNumber(p.opponent_alive_count);
      const margin = asNumber(p.advantage_margin);
      if (lCount !== null && oCount !== null) {
        metrics.push({ label: "Peak state", value: `${lCount}v${oCount}` });
      }
      if (margin !== null) {
        metrics.push({ label: "Margin", value: `+${margin}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${leader} built a ${lCount ?? "?"}v${oCount ?? "?"} numerical advantage.`,
        metrics,
      };
    }

    case "PARITY_RESTORED": {
      const restorer = teamName(teams, p.restoring_team_id);
      const parity = asNumber(p.parity_alive_count);
      if (parity !== null) {
        metrics.push({ label: "State", value: `${parity}v${parity}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${restorer} equalized the round at ${parity ?? "?"}v${parity ?? "?"}.`,
        metrics,
      };
    }

    case "ADVANTAGE_TRANSFERRED": {
      const winner = teamName(teams, p.new_leader_team_id);
      const nCount = asNumber(p.new_leader_alive_count);
      const oCount = asNumber(p.opponent_alive_count);
      if (nCount !== null && oCount !== null) {
        metrics.push({ label: "New lead", value: `${nCount}v${oCount}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${winner} took the numerical lead (${nCount ?? "?"}v${oCount ?? "?"}).`,
        metrics,
      };
    }

    case "UNANSWERED_ELIMINATION_SEQUENCE": {
      const scorer = teamName(teams, p.scoring_team_id);
      const kills = asNumber(p.kill_count);
      const duration = asNumber(p.duration_seconds);
      if (kills !== null) metrics.push({ label: "Unanswered kills", value: `${kills}` });
      if (duration !== null) metrics.push({ label: "Span", value: `${duration.toFixed(2)}s` });
      return {
        factId: fact.fact_id,
        title,
        summary: `${scorer} recorded ${kills ?? "?"} unanswered eliminations${duration !== null ? ` in ${duration.toFixed(2)}s` : ""}.`,
        metrics,
      };
    }

    case "CLUTCH_PERFORMANCE": {
      const player = playerName(players, p.player_id);
      const opps = asNumber(p.opponents_faced);
      const kills = asNumber(p.kills_during_clutch);
      const obj = asBoolean(p.won_via_objective);
      if (opps !== null) metrics.push({ label: "Situation", value: `1v${opps}` });
      if (kills !== null) metrics.push({ label: "Clutch kills", value: `${kills}` });
      if (obj !== null) metrics.push({ label: "Objective", value: obj ? "Completed" : "Elimination" });
      return {
        factId: fact.fact_id,
        title,
        summary: `${player} converted a 1v${opps ?? "?"} situation${obj ? " with objective completion" : ""}.`,
        metrics,
      };
    }

    case "EQUIPMENT_DISPARITY": {
      const winner = teamName(teams, p.winner_team_id);
      const loser = teamName(teams, p.loser_team_id);
      const wVal = asNumber(p.winner_equipment_value);
      const lVal = asNumber(p.loser_equipment_value);
      const ratio = asNumber(p.winner_to_loser_ratio);
      if (wVal !== null) metrics.push({ label: winner, value: `$${wVal.toLocaleString()}` });
      if (lVal !== null) metrics.push({ label: loser, value: `$${lVal.toLocaleString()}` });
      if (ratio !== null) metrics.push({ label: "Ratio", value: `${ratio.toFixed(3)}x` });
      return {
        factId: fact.fact_id,
        title,
        summary: `${winner} ($${wVal?.toLocaleString() ?? "?"}) overcame ${loser} ($${lVal?.toLocaleString() ?? "?"}) starting weapon+armor value.`,
        metrics,
      };
    }

    case "UNDER_EQUIPPED_KILL_WEAPONS": {
      const kills = asNumber(p.verified_under_equipped_kill_count);
      const weapons = Array.isArray(p.kill_weapons)
        ? p.kill_weapons.filter((w): w is string => typeof w === "string")
        : [];
      if (kills !== null) metrics.push({ label: "Verified kills", value: `${kills}` });
      if (weapons.length > 0) metrics.push({ label: "Weapons", value: weapons.join(", ") });
      return {
        factId: fact.fact_id,
        title,
        summary: `Lower-cost kill weapons observed${weapons.length > 0 ? `: ${weapons.join(", ")}` : "."}`,
        metrics,
      };
    }

    case "RESURRECTION_IMPACT": {
      const revived = playerName(players, p.revived_player_id);
      const reviver = playerName(players, p.revived_by_player_id);
      metrics.push({ label: "Revived", value: revived });
      metrics.push({ label: "By", value: reviver });
      return {
        factId: fact.fact_id,
        title,
        summary: `${reviver} revived ${revived}, altering the round's active player balance.`,
        metrics,
      };
    }

    case "OBJECTIVE_RESOLUTION": {
      const status = asString(p.final_objective_status);
      const site = asString(p.plant_site);
      if (status) metrics.push({ label: "Outcome", value: status });
      if (site) metrics.push({ label: "Site", value: site });
      return {
        factId: fact.fact_id,
        title,
        summary: `Objective resolved as ${status ?? "UNKNOWN"}${site ? ` on Site ${site}` : ""}.`,
        metrics,
      };
    }

    default: {
      const entries = Object.entries(p)
        .filter(([k]) => k !== "fact_type")
        .slice(0, 4)
        .map(([k, v]) => ({
          label: k.replaceAll("_", " "),
          value: Array.isArray(v) ? v.join(", ") : String(v ?? "Unavailable"),
        }));
      return {
        factId: fact.fact_id,
        title,
        summary: `Verified ${fact.evidence_status.toLowerCase()} contextual record (${fact.derivation_method}).`,
        metrics: entries,
      };
    }
  }
}

export function extractAdvantageReversalVisual(
  facts: PublicContextualFactDto[],
  teams: TeamDto[]
): AdvantageReversalVisualData | null {
  const peak = facts.find((f) => f.fact_type === "ADVANTAGE_PEAK");
  if (!peak) return null;
  const lCount = asNumber(peak.payload.leader_alive_count);
  const oCount = asNumber(peak.payload.opponent_alive_count);
  if (lCount === null || oCount === null) return null;

  const parity = facts.find((f) => f.fact_type === "PARITY_RESTORED");
  const transfer = facts.find((f) => f.fact_type === "ADVANTAGE_TRANSFERRED");
  const burst = facts.find((f) => f.fact_type === "UNANSWERED_ELIMINATION_SEQUENCE");

  const pCount = parity ? asNumber(parity.payload.parity_alive_count) : null;
  const tLeader = transfer ? asNumber(transfer.payload.new_leader_alive_count) : null;
  const tOpp = transfer ? asNumber(transfer.payload.opponent_alive_count) : null;

  return {
    leaderTeamName: teamName(teams, peak.payload.leader_team_id),
    peakRatioLabel: `${lCount}v${oCount}`,
    parityCountLabel: pCount !== null ? `${pCount}v${pCount}` : null,
    transferCountLabel: tLeader !== null && tOpp !== null ? `${tLeader}v${tOpp}` : null,
    burstDurationSeconds: burst ? asNumber(burst.payload.duration_seconds) : null,
    burstKillCount: burst ? asNumber(burst.payload.kill_count) : null,
  };
}

export function extractClutchVisual(
  facts: PublicContextualFactDto[],
  teams: TeamDto[],
  players: PlayerDto[]
): ClutchVisualData | null {
  const clutch = facts.find((f) => f.fact_type === "CLUTCH_PERFORMANCE");
  if (!clutch) return null;
  const opps = asNumber(clutch.payload.opponents_faced);
  if (opps === null) return null;
  const hasRevive = facts.some((f) => f.fact_type === "RESURRECTION_IMPACT");

  return {
    playerName: playerName(players, clutch.payload.player_id),
    teamName: teamName(teams, clutch.payload.team_id),
    defeatedLabel: `1v${opps}`,
    killsInClutch: asNumber(clutch.payload.kills_during_clutch),
    objectiveCompleted: asBoolean(clutch.payload.won_via_objective) ?? false,
    resurrectionNote: hasRevive,
  };
}

export function extractEconomyUpsetVisual(
  facts: PublicContextualFactDto[],
  teams: TeamDto[]
): EconomyUpsetVisualData | null {
  const eco = facts.find((f) => f.fact_type === "EQUIPMENT_DISPARITY");
  if (!eco) return null;
  const wVal = asNumber(eco.payload.winner_equipment_value);
  const lVal = asNumber(eco.payload.loser_equipment_value);
  if (wVal === null || lVal === null) return null;

  return {
    winnerTeamName: teamName(teams, eco.payload.winner_team_id),
    loserTeamName: teamName(teams, eco.payload.loser_team_id),
    winnerEquipment: wVal,
    loserEquipment: lVal,
    ratioValue: asNumber(eco.payload.winner_to_loser_ratio),
    disparityValue: asNumber(eco.payload.equipment_deficit),
  };
}
