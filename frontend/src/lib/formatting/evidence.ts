import type {
  PlayerDto,
  PublicContextualFactDto,
  TeamDto,
} from "@/types/api";

export interface FormattedFactDetail {
  factId: string;
  title: string;
  summary: string;
  metrics: Array<{ label: string; value: string }>;
}

export interface AdvantageReversalVisualData {
  disadvantagedTeamName: string;
  peakLeaderTeamName: string;
  peakRatioLabel: string;
  parityCountLabel: string | null;
  transferCountLabel: string | null;
  burstDurationSeconds: number | null;
  burstKillCount: number | null;
  resurrectionAssisted: boolean;
}

export interface ClutchVisualData {
  playerName: string;
  teamName: string;
  defeatedLabel: string;
  killsInClutch: number;
  objectiveCompleted: boolean;
  endingReason: string | null;
  resurrectionNote: boolean;
  isExplicitSourceNotable?: boolean;
  clutchCategory?: string | null;
}

export interface EconomyUpsetVisualData {
  winnerTeamName: string;
  loserTeamName: string;
  winnerEquipment: number;
  loserEquipment: number;
  ratioValue: number;
  disparityValue: number;
  valuationMethod?: string | null;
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

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

export function formatCredits(value: number): string {
  return `${value.toLocaleString()} cr`;
}

function preferCitedFact(
  facts: PublicContextualFactDto[],
  factType: string,
  citedFactIds?: Set<string>
): PublicContextualFactDto | undefined {
  const matching = facts.filter((f) => f.fact_type === factType);
  if (matching.length === 0) return undefined;
  if (citedFactIds && citedFactIds.size > 0) {
    const cited = matching.find((f) => citedFactIds.has(f.fact_id));
    if (cited) return cited;
  }
  return matching[0];
}

export function formatContextualFact(
  fact: PublicContextualFactDto,
  teams: TeamDto[],
  players: PlayerDto[]
): FormattedFactDetail {
  const title = FACT_TITLES[fact.fact_type] ?? `Verified Fact (${fact.fact_type})`;
  const p = asRecord(fact.payload);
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
      const losingTeam = teamName(teams, p.losing_team_id);
      const winningTeam = teamName(teams, p.winning_team_id);
      const loserSurv = asNumber(p.loser_surviving);
      const winnerSurv = asNumber(p.winner_surviving);
      const margin = asNumber(p.advantage_margin);
      if (loserSurv !== null && winnerSurv !== null) {
        metrics.push({ label: "Peak state", value: `${loserSurv}v${winnerSurv}` });
      }
      if (margin !== null) {
        metrics.push({ label: "Margin", value: `+${margin}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${losingTeam} built a ${loserSurv ?? "?"}v${winnerSurv ?? "?"} numerical lead over ${winningTeam}.`,
        metrics,
      };
    }

    case "PARITY_RESTORED": {
      const restorer = asString(p.restoring_player_id)
        ? playerName(players, p.restoring_player_id)
        : null;
      const aliveMap = asRecord(p.alive_at_parity);
      const vals = Object.values(aliveMap).filter(
        (v): v is number => typeof v === "number" && Number.isFinite(v)
      );
      const parityCount = vals.length >= 2 ? vals[0] : null;
      const secs = asNumber(p.seconds_from_earliest_advantage);
      if (parityCount !== null) {
        metrics.push({ label: "State", value: `${parityCount}v${parityCount}` });
      }
      if (secs !== null) {
        metrics.push({ label: "Recovery time", value: `${secs.toFixed(2)}s` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${restorer ?? "The trailing team"} equalized the round at ${parityCount ?? "?"}v${parityCount ?? "?"}.`,
        metrics,
      };
    }

    case "ADVANTAGE_TRANSFERRED": {
      const winner = teamName(teams, p.winning_team_id);
      const loserId = asString(p.losing_team_id);
      const winnerId = asString(p.winning_team_id);
      const counts = asRecord(p.alive_after_transfer);
      const wCount = winnerId ? asNumber(counts[winnerId]) : null;
      const lCount = loserId ? asNumber(counts[loserId]) : null;
      if (wCount !== null && lCount !== null) {
        metrics.push({ label: "New lead", value: `${wCount}v${lCount}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${winner} took the numerical lead (${wCount ?? "?"}v${lCount ?? "?"}).`,
        metrics,
      };
    }

    case "OBJECTIVE_WIN_AGAINST_NUMBERS": {
      const reason = asString(p.ending_reason);
      if (reason) metrics.push({ label: "Outcome", value: reason });
      return {
        factId: fact.fact_id,
        title,
        summary: `Objective victory secured${reason ? ` (${reason})` : ""} while trailing in numbers without restoring parity.`,
        metrics,
      };
    }

    case "UNANSWERED_ELIMINATION_SEQUENCE": {
      const scorer = teamName(teams, p.team_id);
      const kills = asNumber(p.elimination_count);
      const duration = asNumber(p.duration_seconds);
      const status = asString(p.answering_kill_status);
      if (kills !== null) metrics.push({ label: "Unanswered kills", value: `${kills}` });
      if (duration !== null) metrics.push({ label: "Span", value: `${duration.toFixed(2)}s` });
      if (status) metrics.push({ label: "Response", value: status.replaceAll("_", " ") });
      return {
        factId: fact.fact_id,
        title,
        summary: `${scorer} recorded ${kills ?? "?"} unanswered eliminations${duration !== null ? ` in ${duration.toFixed(2)}s` : ""}.`,
        metrics,
      };
    }

    case "PLAYER_MULTI_KILL": {
      const player = playerName(players, p.player_id);
      const kills = asNumber(p.kill_count);
      const span = asNumber(p.span_seconds);
      if (kills !== null) metrics.push({ label: "Kills", value: `${kills}` });
      if (span !== null) metrics.push({ label: "Span", value: `${span.toFixed(2)}s` });
      return {
        factId: fact.fact_id,
        title,
        summary: `${player} secured ${kills ?? "?"} eliminations in the round.`,
        metrics,
      };
    }

    case "CLUTCH_PERFORMANCE": {
      const player = playerName(players, p.clutch_player_id);
      const opps = asNumber(p.opponent_count);
      const kills = asNumber(p.subsequent_clutch_player_kills);
      const reason = asString(p.ending_reason);
      const isSourceNotable = fact.derivation_method === "explicit_source_clutch_notable";
      if (opps !== null) metrics.push({ label: "Situation", value: `1v${opps}` });
      if (isSourceNotable) {
        metrics.push({ label: "Source", value: "Round notable" });
      } else if (kills !== null) {
        metrics.push({ label: "Clutch kills", value: `${kills}` });
      }
      if (reason) metrics.push({ label: "Resolution", value: reason });
      return {
        factId: fact.fact_id,
        title,
        summary: `${player} converted a 1v${opps ?? "?"} situation${reason ? ` (${reason})` : ""}.`,
        metrics,
      };
    }

    case "EQUIPMENT_DISPARITY": {
      const winner = teamName(teams, p.winning_team_id);
      const loser = teamName(teams, p.losing_team_id);
      const wVal = asNumber(p.winner_equipment_value);
      const lVal = asNumber(p.loser_equipment_value);
      const ratio = asNumber(p.equipment_ratio);
      const valMethod = asString(p.valuation_method);
      const isSourceLoadout = valMethod === "SOURCE_LOADOUT_VALUE";
      if (wVal !== null) metrics.push({ label: winner, value: formatCredits(wVal) });
      if (lVal !== null) metrics.push({ label: loser, value: formatCredits(lVal) });
      if (ratio !== null) metrics.push({ label: "Ratio", value: `${ratio.toFixed(3)}x` });
      if (isSourceLoadout) {
        metrics.push({ label: "Valuation", value: "Source loadout value" });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${winner} (${wVal !== null ? formatCredits(wVal) : "?"}) overcame ${loser} (${lVal !== null ? formatCredits(lVal) : "?"}) ${isSourceLoadout ? "source-reported loadout value" : "starting weapon+armor value"}.`,
        metrics,
      };
    }

    case "UNDER_EQUIPPED_KILL_WEAPONS": {
      const team = teamName(teams, p.team_id);
      const priced = asNumber(p.verified_priced_kill_count);
      const unknownCount = asNumber(p.unknown_weapon_count);
      const entries = Array.isArray(p.kill_weapons) ? p.kill_weapons : [];
      const weaponNames = Array.from(
        new Set(
          entries
            .map((entry) => asString(asRecord(entry).weapon_name))
            .filter((name): name is string => name !== null)
        )
      );
      if (priced !== null) metrics.push({ label: "Priced kills", value: `${priced}` });
      if (unknownCount !== null && unknownCount > 0) {
        metrics.push({ label: "Unknown weapons", value: `${unknownCount}` });
      }
      if (weaponNames.length > 0) {
        metrics.push({ label: "Weapons", value: weaponNames.join(", ") });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${team} recorded ${entries.length} kills while out-equipped${weaponNames.length > 0 ? ` (${weaponNames.join(", ")})` : ""}.`,
        metrics,
      };
    }

    case "OBSERVED_WEAPON_CHANGE": {
      const player = playerName(players, p.player_id);
      const observed = asString(p.observed_kill_weapon);
      if (observed) metrics.push({ label: "Observed weapon", value: observed });
      return {
        factId: fact.fact_id,
        title,
        summary: `${player} scored a kill with ${observed ?? "an upgraded weapon"} differing from starting loadout.`,
        metrics,
      };
    }

    case "SPIKE_PLANT_CONTEXT": {
      const planter = asString(p.planter_id) ? playerName(players, p.planter_id) : null;
      const site = asString(p.spike_site);
      const t = asNumber(p.elapsed_seconds);
      if (site) metrics.push({ label: "Site", value: site });
      if (t !== null) metrics.push({ label: "Planted at", value: `${t.toFixed(1)}s` });
      return {
        factId: fact.fact_id,
        title,
        summary: `${planter ?? "Attacker"} planted the spike${site ? ` on Site ${site}` : ""}.`,
        metrics,
      };
    }

    case "OBJECTIVE_RESOLUTION": {
      const status = asString(p.objective_status);
      const attempts = asNumber(p.defuse_attempts);
      const interruptions = asNumber(p.defuse_interruptions);
      if (status) metrics.push({ label: "Status", value: status });
      if (attempts !== null && attempts > 0) {
        metrics.push({ label: "Defuse attempts", value: `${attempts}` });
      }
      if (interruptions !== null && interruptions > 0) {
        metrics.push({ label: "Interruptions", value: `${interruptions}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `Objective resolved as ${status ?? "UNKNOWN"}${attempts ? ` (${attempts} defuse ${attempts === 1 ? "attempt" : "attempts"})` : ""}.`,
        metrics,
      };
    }

    case "RESURRECTION_IMPACT": {
      const revived = playerName(players, p.revived_player_id);
      const reviver = asString(p.reviver_id) ? playerName(players, p.reviver_id) : "Teammate";
      const subKills = asNumber(p.subsequent_kills_by_revived_player);
      metrics.push({ label: "Revived", value: revived });
      metrics.push({ label: "By", value: reviver });
      if (subKills !== null && subKills > 0) {
        metrics.push({ label: "Post-revive kills", value: `${subKills}` });
      }
      return {
        factId: fact.fact_id,
        title,
        summary: `${reviver} revived ${revived}, restoring an active player mid-round.`,
        metrics,
      };
    }

    case "TEMPORARY_DOWNED_STATE": {
      const downed = playerName(players, p.downed_player_id);
      const recovered = asBoolean(p.recovered);
      return {
        factId: fact.fact_id,
        title,
        summary: `${downed} entered a temporary downed state${recovered ? " and recovered" : ""}.`,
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
  teams: TeamDto[],
  citedFactIds?: Set<string>
): AdvantageReversalVisualData | null {
  const peak = preferCitedFact(facts, "ADVANTAGE_PEAK", citedFactIds);
  if (!peak) return null;
  const p = asRecord(peak.payload);

  const losingTeamId = asString(p.losing_team_id);
  const winningTeamId = asString(p.winning_team_id);
  const loserSurv = asNumber(p.loser_surviving);
  const winnerSurv = asNumber(p.winner_surviving);
  if (!losingTeamId || !winningTeamId || loserSurv === null || winnerSurv === null) {
    return null;
  }

  const parity = preferCitedFact(facts, "PARITY_RESTORED", citedFactIds);
  const transfer = preferCitedFact(facts, "ADVANTAGE_TRANSFERRED", citedFactIds);

  // Only bind an UNANSWERED_ELIMINATION_SEQUENCE belonging to the recovering/winning team
  // when it is cited or overlaps the turning-point events (never attach a disjoint burst).
  const turningPointEvents = new Set<string>([
    ...peak.supporting_event_ids,
    ...(parity?.supporting_event_ids ?? []),
    ...(transfer?.supporting_event_ids ?? []),
  ]);
  const winningBursts = facts.filter(
    (f) =>
      f.fact_type === "UNANSWERED_ELIMINATION_SEQUENCE" &&
      asString(asRecord(f.payload).team_id) === winningTeamId
  );
  const overlapsTurningPoint = (f: PublicContextualFactDto) =>
    f.supporting_event_ids.length === 0 ||
    turningPointEvents.size === 0 ||
    f.supporting_event_ids.some((id) => turningPointEvents.has(id));
  const burst = citedFactIds
    ? winningBursts.find((f) => citedFactIds.has(f.fact_id)) ??
      winningBursts.find(
        (f) =>
          f.supporting_event_ids.length > 0 &&
          turningPointEvents.size > 0 &&
          f.supporting_event_ids.some((id) => turningPointEvents.has(id))
      )
    : winningBursts.find(overlapsTurningPoint);

  let parityCountLabel: string | null = null;
  if (parity) {
    const aliveAtParity = asRecord(asRecord(parity.payload).alive_at_parity);
    const wParity = asNumber(aliveAtParity[winningTeamId]);
    const lParity = asNumber(aliveAtParity[losingTeamId]);
    if (wParity !== null && lParity !== null) {
      parityCountLabel = `${wParity}v${lParity}`;
    }
  }

  let transferCountLabel: string | null = null;
  if (transfer) {
    const tCounts = asRecord(asRecord(transfer.payload).alive_after_transfer);
    const wAfter = asNumber(tCounts[winningTeamId]);
    const lAfter = asNumber(tCounts[losingTeamId]);
    if (wAfter !== null && lAfter !== null) {
      transferCountLabel = `${wAfter}v${lAfter}`;
    }
  }

  const burstPayload = burst ? asRecord(burst.payload) : null;
  return {
    peakLeaderTeamName: teamName(teams, losingTeamId),
    disadvantagedTeamName: teamName(teams, winningTeamId),
    peakRatioLabel: `${loserSurv}v${winnerSurv}`,
    parityCountLabel,
    transferCountLabel,
    burstDurationSeconds: burstPayload ? asNumber(burstPayload.duration_seconds) : null,
    burstKillCount: burstPayload ? asNumber(burstPayload.elimination_count) : null,
    resurrectionAssisted: facts.some((f) => f.fact_type === "RESURRECTION_IMPACT"),
  };
}

export function extractClutchVisual(
  facts: PublicContextualFactDto[],
  teams: TeamDto[],
  players: PlayerDto[],
  citedFactIds?: Set<string>
): ClutchVisualData | null {
  const clutch = preferCitedFact(facts, "CLUTCH_PERFORMANCE", citedFactIds);
  if (!clutch) return null;
  const p = asRecord(clutch.payload);

  const playerId = asString(p.clutch_player_id);
  const winningTeamId = asString(p.winning_team_id);
  const opps = asNumber(p.opponent_count);
  const kills = asNumber(p.subsequent_clutch_player_kills);
  if (!playerId || !winningTeamId || opps === null || kills === null) {
    return null;
  }
  const endingReason = asString(p.ending_reason);
  const objFact = preferCitedFact(facts, "OBJECTIVE_RESOLUTION", citedFactIds);
  const objStatus = objFact ? asString(asRecord(objFact.payload).objective_status) : null;
  const objectiveCompleted =
    objStatus === "DEFUSED" ||
    objStatus === "DETONATED" ||
    endingReason === "DEFUSE" ||
    endingReason === "DETONATE";

  return {
    playerName: playerName(players, playerId),
    teamName: teamName(teams, winningTeamId),
    defeatedLabel: `1v${opps}`,
    killsInClutch: kills,
    objectiveCompleted,
    endingReason,
    resurrectionNote: facts.some((f) => f.fact_type === "RESURRECTION_IMPACT"),
    isExplicitSourceNotable: clutch.derivation_method === "explicit_source_clutch_notable",
    clutchCategory: asString(p.clutch_category),
  };
}

export function extractEconomyUpsetVisual(
  facts: PublicContextualFactDto[],
  teams: TeamDto[],
  citedFactIds?: Set<string>
): EconomyUpsetVisualData | null {
  const eco = preferCitedFact(facts, "EQUIPMENT_DISPARITY", citedFactIds);
  if (!eco) return null;
  const p = asRecord(eco.payload);

  const winningTeamId = asString(p.winning_team_id);
  const losingTeamId = asString(p.losing_team_id);
  const wVal = asNumber(p.winner_equipment_value);
  const lVal = asNumber(p.loser_equipment_value);
  const ratio = asNumber(p.equipment_ratio);
  const diff = asNumber(p.equipment_value_difference);
  if (
    !winningTeamId ||
    !losingTeamId ||
    wVal === null ||
    lVal === null ||
    ratio === null ||
    diff === null
  ) {
    return null;
  }

  return {
    winnerTeamName: teamName(teams, winningTeamId),
    loserTeamName: teamName(teams, losingTeamId),
    winnerEquipment: wVal,
    loserEquipment: lVal,
    ratioValue: ratio,
    disparityValue: diff,
    valuationMethod: asString(p.valuation_method),
  };
}
