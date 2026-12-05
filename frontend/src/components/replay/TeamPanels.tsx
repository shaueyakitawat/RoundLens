"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import { formatOptionalCredits, getTeamPalette } from "@/lib/formatting/presentation";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto, PlayerLifeState, TeamDto } from "@/types/api";

interface TeamPanelsProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
}

function PlayerStatusCell({ status }: { status: PlayerLifeState }) {
  switch (status) {
    case "ALIVE":
      return (
        <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#237557]">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Alive</span>
        </span>
      );
    case "DOWNED":
      return <ClayChip tone="warning">DOWNED</ClayChip>;
    case "ELIMINATED":
      return <span className="text-xs font-medium text-[#737985]">Eliminated</span>;
    case "UNKNOWN":
    default:
      return <ClayChip tone="neutral">UNKNOWN</ClayChip>;
  }
}

interface TeamColumnProps {
  team: TeamDto;
  slotIndex: number;
  players: MatchDetailDto["roster"];
  loadoutMap: Map<string, NonNullable<ReplayMachineState["roundStart"]>["start_loadouts"][number]>;
  playerStates: Record<string, PlayerLifeState>;
  activeCount: number | null | undefined;
  survivingCount: number | null | undefined;
  equipmentValue: number | null | undefined;
  stateQuality: ReplayMachineState["currentStateQuality"];
  showEquipmentMobile: boolean;
}

function TeamColumn({
  team,
  slotIndex,
  players,
  loadoutMap,
  playerStates,
  activeCount,
  survivingCount,
  equipmentValue,
  stateQuality,
  showEquipmentMobile,
}: TeamColumnProps) {
  const palette = getTeamPalette(team, slotIndex);
  const showSurviving =
    survivingCount !== null &&
    survivingCount !== undefined &&
    activeCount !== null &&
    activeCount !== undefined &&
    survivingCount !== activeCount;

  const qualityTone =
    stateQuality === "RELIABLE"
      ? "neutral"
      : stateQuality === "UNCERTAIN"
        ? "warning"
        : "error";

  return (
    <div className="clay-card overflow-hidden">
      {/* Team Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E3E4E0] bg-[#F8F8F6] px-4 py-3">
        <div className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="h-2.5 w-2.5 rounded-full"
            style={{ backgroundColor: palette.accentHex }}
          />
          <h3 className="font-display text-sm font-bold text-[#20232D] sm:text-base">
            {team.name}
          </h3>
          <ClayChip tone={qualityTone} className="text-[11px]">
            {stateQuality}
          </ClayChip>
        </div>

        <div className="flex items-center gap-1.5 text-xs text-[#555B66] tabular-nums">
          <span>Active:</span>
          <span className="font-semibold text-[#20232D]">
            {activeCount === null || activeCount === undefined ? "Unavailable" : activeCount}
          </span>
          {showSurviving ? (
            <span className="font-medium text-[#886222]">(Surviving: {survivingCount})</span>
          ) : null}
        </div>
      </div>

      {/* Sub-header: Starting Credits Summary */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECECE8] px-4 py-2 text-xs text-[#555B66]">
        <span>Starting equipment (weapon + armor)</span>
        <span className="font-mono font-semibold text-[#20232D] tabular-nums">
          {formatOptionalCredits(equipmentValue)}
          {equipmentValue !== null && equipmentValue !== undefined ? " · Excl. utility" : ""}
        </span>
      </div>

      {/* Compact Divider Roster Rows */}
      <ul className="divide-y divide-[#ECECE8]">
        {players.map((player) => {
          const status = playerStates[player.player_id] ?? "ALIVE";
          const loadout = loadoutMap.get(player.player_id);
          const weaponText = loadout?.primary_weapon_name ?? "No primary";
          const armorText = loadout?.armor_name ?? "No armor";
          const loadoutCredits =
            loadout?.equipment_value !== null && loadout?.equipment_value !== undefined
              ? `${loadout.equipment_value.toLocaleString()} cr`
              : "N/A";
          const isEliminated = status === "ELIMINATED";

          return (
            <li
              key={player.player_id}
              className={`flex items-center justify-between gap-3 px-4 py-2.5 transition-colors ${
                status === "DOWNED"
                  ? "bg-[#FBF5EA]"
                  : isEliminated
                    ? "bg-[#F8F8F6] opacity-70"
                    : "bg-white"
              }`}
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <div
                  aria-hidden="true"
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] font-display text-xs font-bold ${
                    isEliminated
                      ? "bg-[#EAEBE7] text-[#737985]"
                      : palette.avatarBadgeClass
                  }`}
                >
                  {player.display_name.slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span
                      className={`truncate text-sm font-semibold ${
                        isEliminated
                          ? "text-[#555B66] line-through decoration-[#A3A8B5]"
                          : "text-[#20232D]"
                      }`}
                    >
                      {player.display_name}
                    </span>
                    {player.agent_name ? (
                      <span className="text-xs text-[#737985]">{player.agent_name}</span>
                    ) : null}
                  </div>
                  <div
                    className={`truncate text-xs text-[#555B66] ${
                      showEquipmentMobile ? "block" : "hidden sm:block"
                    }`}
                  >
                    {weaponText} · {armorText} ({loadoutCredits})
                  </div>
                </div>
              </div>

              <div className="shrink-0">
                <PlayerStatusCell status={status} />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function TeamPanels({ matchDetail, state }: TeamPanelsProps) {
  const [showEquipmentMobile, setShowEquipmentMobile] = useState(false);

  const teamA = matchDetail.teams[0];
  const teamB = matchDetail.teams[1];
  const players = state.roundStart?.players ?? matchDetail.roster;

  const loadoutMap = new Map(
    (state.roundStart?.start_loadouts ?? []).map((item) => [item.player_id, item])
  );
  const eqByTeam = new Map(
    (state.roundStart?.team_equipment ?? []).map((item) => [item.team_id, item])
  );

  const teamAPlayers = players.filter((p) => p.team_id === teamA?.team_id);
  const teamBPlayers = players.filter((p) => p.team_id === teamB?.team_id);

  return (
    <section aria-label="Team states and starting loadouts" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base font-bold text-[#20232D] sm:text-lg">
          Team lineups
        </h2>
        <button
          type="button"
          onClick={() => setShowEquipmentMobile((prev) => !prev)}
          className="inline-flex min-h-8 items-center gap-1 rounded-full border border-[#D9DBD5] bg-white px-3 py-1 text-xs font-medium text-[#555B66] sm:hidden"
        >
          <span>{showEquipmentMobile ? "Hide equipment" : "Show equipment"}</span>
          {showEquipmentMobile ? (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {teamA ? (
          <TeamColumn
            team={teamA}
            slotIndex={0}
            players={teamAPlayers}
            loadoutMap={loadoutMap}
            playerStates={state.currentPlayerStates}
            activeCount={state.currentActiveCounts[teamA.team_id]}
            survivingCount={state.currentSurvivingCounts[teamA.team_id]}
            equipmentValue={eqByTeam.get(teamA.team_id)?.equipment_value}
            stateQuality={state.currentStateQuality}
            showEquipmentMobile={showEquipmentMobile}
          />
        ) : null}

        {teamB ? (
          <TeamColumn
            team={teamB}
            slotIndex={1}
            players={teamBPlayers}
            loadoutMap={loadoutMap}
            playerStates={state.currentPlayerStates}
            activeCount={state.currentActiveCounts[teamB.team_id]}
            survivingCount={state.currentSurvivingCounts[teamB.team_id]}
            equipmentValue={eqByTeam.get(teamB.team_id)?.equipment_value}
            stateQuality={state.currentStateQuality}
            showEquipmentMobile={showEquipmentMobile}
          />
        ) : null}
      </div>
    </section>
  );
}
