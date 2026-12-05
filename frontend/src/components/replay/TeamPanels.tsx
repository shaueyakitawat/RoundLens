"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Shield, UserCheck, UserMinus, UserX } from "lucide-react";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { formatOptionalCredits, getTeamPalette } from "@/lib/formatting/presentation";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto, PlayerLifeState, TeamDto } from "@/types/api";

interface TeamPanelsProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
}

function PlayerStatusBadge({ status }: { status: PlayerLifeState }) {
  switch (status) {
    case "ALIVE":
      return (
        <ClayChip tone="positive" className="text-[10px]">
          <UserCheck className="h-3 w-3" aria-hidden="true" />
          <span>ALIVE</span>
        </ClayChip>
      );
    case "DOWNED":
      return (
        <ClayChip tone="warning" className="text-[10px]">
          <UserMinus className="h-3 w-3" aria-hidden="true" />
          <span>DOWNED</span>
        </ClayChip>
      );
    case "ELIMINATED":
      return (
        <ClayChip tone="error" className="text-[10px]">
          <UserX className="h-3 w-3" aria-hidden="true" />
          <span>ELIMINATED</span>
        </ClayChip>
      );
    case "UNKNOWN":
    default:
      return <ClayChip tone="neutral" className="text-[10px]">UNKNOWN</ClayChip>;
  }
}

interface SingleTeamCardProps {
  team: TeamDto;
  slotIndex: number;
  players: MatchDetailDto["roster"];
  loadoutMap: Map<string, NonNullable<ReplayMachineState["roundStart"]>["start_loadouts"][number]>;
  playerStates: Record<string, PlayerLifeState>;
  activeCount: number | null | undefined;
  survivingCount: number | null | undefined;
  equipmentValue: number | null | undefined;
  stateQuality: ReplayMachineState["currentStateQuality"];
  expandedMobile: boolean;
}

function SingleTeamCard({
  team,
  slotIndex,
  players,
  loadoutMap,
  playerStates,
  activeCount,
  survivingCount,
  equipmentValue,
  stateQuality,
  expandedMobile,
}: SingleTeamCardProps) {
  const palette = getTeamPalette(team, slotIndex);
  const showSurviving =
    survivingCount !== null &&
    survivingCount !== undefined &&
    activeCount !== null &&
    activeCount !== undefined &&
    survivingCount !== activeCount;

  const qualityTone =
    stateQuality === "RELIABLE"
      ? "positive"
      : stateQuality === "UNCERTAIN"
        ? "warning"
        : "neutral";

  return (
    <ClayCard variant="surface" padding="sm" className="rounded-[24px] sm:p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className={`h-3 w-3 rounded-full ${palette.dotClass}`}
          />
          <h3 className="font-display text-sm font-extrabold text-[#24233B] sm:text-base">
            {team.name}
          </h3>
          <ClayChip tone={qualityTone} className="text-[10px]">
            {stateQuality}
          </ClayChip>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="text-[#615D78]">Active:</span>
          <span className="font-mono font-bold text-[#24233B] tabular-nums">
            {activeCount === null || activeCount === undefined ? "Unavailable" : activeCount}
          </span>
          {showSurviving ? (
            <span className="text-[11px] font-semibold text-[#8A5A16]">
              (Surviving: {survivingCount})
            </span>
          ) : null}
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-[14px] bg-[#ECE8F7]/85 px-3 py-1.5 text-xs shadow-[inset_0_1.5px_3px_rgba(95,86,138,0.16)]">
        <span className="font-medium text-[#615D78]">Starting Equipment (Weapon + Armor)</span>
        <span className="font-mono font-bold text-[#24233B] tabular-nums">
          {formatOptionalCredits(equipmentValue)}
          {equipmentValue !== null && equipmentValue !== undefined ? " · Excl. utility" : ""}
        </span>
      </div>

      <div className={`mt-2.5 space-y-2 ${expandedMobile ? "block" : "hidden sm:block"}`}>
        {players.map((player) => {
          const status = playerStates[player.player_id] ?? "ALIVE";
          const loadout = loadoutMap.get(player.player_id);
          const weaponText = loadout?.primary_weapon_name ?? "No primary";
          const armorText = loadout?.armor_name ? `${loadout.armor_name}` : "No armor";
          const loadoutCredits =
            loadout?.equipment_value !== null && loadout?.equipment_value !== undefined
              ? `${loadout.equipment_value.toLocaleString()} cr`
              : "N/A";

          const rowSurfaceClass =
            status === "ALIVE"
              ? palette.aliveRowClass
              : status === "DOWNED"
                ? "bg-[#FFF6E5] border-[#F8D89B] shadow-[0_6px_14px_-10px_rgba(138,90,22,0.22),inset_0_2px_3px_rgba(255,255,255,0.9)]"
                : status === "ELIMINATED"
                  ? "bg-[#E7E2F2] border-white/60 opacity-75 shadow-[inset_0_2px_5px_rgba(95,86,138,0.18)]"
                  : "bg-[#EFEBF8] border-white/70 shadow-[inset_0_1px_3px_rgba(95,86,138,0.12)]";

          return (
            <div
              key={player.player_id}
              className={`flex items-center justify-between gap-2.5 rounded-[16px] border px-3 py-2 transition-all duration-150 ${rowSurfaceClass}`}
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <div
                  aria-hidden="true"
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-[11px] font-display text-xs font-extrabold shadow-[inset_0_1.5px_2px_rgba(255,255,255,0.8)] ${
                    status === "ELIMINATED"
                      ? "bg-[#DCD6EB] text-[#6C6684]"
                      : palette.avatarBadgeClass
                  }`}
                >
                  {player.display_name.slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`truncate text-sm font-bold ${
                        status === "ELIMINATED"
                          ? "text-[#615D78] line-through decoration-[#8E87A8]"
                          : "text-[#24233B]"
                      }`}
                    >
                      {player.display_name}
                    </span>
                    {player.agent_name ? (
                      <span className="hidden rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-semibold text-[#615D78] sm:inline">
                        {player.agent_name}
                      </span>
                    ) : null}
                  </div>
                  <div className="truncate text-[11px] text-[#615D78]">
                    Start: {weaponText} · {armorText} ({loadoutCredits})
                  </div>
                </div>
              </div>

              <div className="shrink-0">
                <PlayerStatusBadge status={status} />
              </div>
            </div>
          );
        })}
      </div>
    </ClayCard>
  );
}

export function TeamPanels({ matchDetail, state }: TeamPanelsProps) {
  const [expandedMobile, setExpandedMobile] = useState(false);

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
    <section aria-label="Team states and starting loadouts" className="space-y-4">
      <div className="flex items-center justify-between gap-2 sm:hidden">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#615D78]">
          <Shield className="h-3.5 w-3.5 text-[#7856E8]" aria-hidden="true" />
          <span>Team Rosters &amp; Economy</span>
        </div>
        <button
          type="button"
          onClick={() => setExpandedMobile((prev) => !prev)}
          className="clay-button inline-flex min-h-9 items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold text-[#24233B]"
        >
          <span>{expandedMobile ? "Hide Loadouts" : "Show Loadouts"}</span>
          {expandedMobile ? (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      {teamA ? (
        <SingleTeamCard
          team={teamA}
          slotIndex={0}
          players={teamAPlayers}
          loadoutMap={loadoutMap}
          playerStates={state.currentPlayerStates}
          activeCount={state.currentActiveCounts[teamA.team_id]}
          survivingCount={state.currentSurvivingCounts[teamA.team_id]}
          equipmentValue={eqByTeam.get(teamA.team_id)?.equipment_value}
          stateQuality={state.currentStateQuality}
          expandedMobile={expandedMobile}
        />
      ) : null}

      {teamB ? (
        <SingleTeamCard
          team={teamB}
          slotIndex={1}
          players={teamBPlayers}
          loadoutMap={loadoutMap}
          playerStates={state.currentPlayerStates}
          activeCount={state.currentActiveCounts[teamB.team_id]}
          survivingCount={state.currentSurvivingCounts[teamB.team_id]}
          equipmentValue={eqByTeam.get(teamB.team_id)?.equipment_value}
          stateQuality={state.currentStateQuality}
          expandedMobile={expandedMobile}
        />
      ) : null}
    </section>
  );
}
