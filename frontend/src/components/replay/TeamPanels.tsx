"use client";

import { AlertCircle, ChevronDown, ChevronUp, HeartPulse, ShieldCheck, Skull, HelpCircle } from "lucide-react";
import { useState } from "react";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type {
  MatchDetailDto,
  PlayerDto,
  PlayerLifeState,
  PlayerStartLoadoutDto,
  TeamDto,
} from "@/types/api";

interface TeamPanelsProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
}

function lifeStateBadge(lifeState: PlayerLifeState) {
  switch (lifeState) {
    case "ALIVE":
      return {
        label: "ALIVE",
        cls: "border-emerald-500/30 bg-emerald-500/15 text-emerald-300",
        Icon: ShieldCheck,
      };
    case "DOWNED":
      return {
        label: "DOWNED",
        cls: "border-amber-500/40 bg-amber-500/15 text-amber-300",
        Icon: HeartPulse,
      };
    case "ELIMINATED":
      return {
        label: "ELIMINATED",
        cls: "border-[#262D3B] bg-[#0B0D12] text-[#6B7280]",
        Icon: Skull,
      };
    default:
      return {
        label: "UNKNOWN",
        cls: "border-amber-500/30 bg-amber-500/10 text-amber-200",
        Icon: HelpCircle,
      };
  }
}

interface SingleTeamCardProps {
  team: TeamDto;
  accentHex: string;
  players: PlayerDto[];
  loadoutsByPlayer: Map<string, PlayerStartLoadoutDto>;
  playerStates: Record<string, PlayerLifeState>;
  activeCount: number | null | undefined;
  survivingCount: number | null | undefined;
  teamEquipmentValue: number | null | undefined;
  valuationMethod: string | null | undefined;
  stateQuality: ReplayMachineState["currentStateQuality"];
}

function SingleTeamCard({
  team,
  accentHex,
  players,
  loadoutsByPlayer,
  playerStates,
  activeCount,
  survivingCount,
  teamEquipmentValue,
  valuationMethod,
  stateQuality,
}: SingleTeamCardProps) {
  const [collapsed, setCollapsed] = useState(false);

  const showDownedSplit =
    typeof activeCount === "number" &&
    typeof survivingCount === "number" &&
    activeCount !== survivingCount;

  return (
    <div className="rounded-xl border border-[#262D3B] bg-[#141820] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#262D3B] pb-3">
        <div className="flex items-center gap-2.5">
          <span
            className="h-3 w-3 rounded-full"
            style={{ backgroundColor: accentHex }}
            aria-hidden="true"
          />
          <h2 className="text-sm font-semibold text-[#F3F4F6]">{team.name}</h2>
          {stateQuality !== "RELIABLE" && (
            <span
              title={`State quality: ${stateQuality}`}
              className="inline-flex items-center gap-1 rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-200"
            >
              <AlertCircle className="h-3 w-3" aria-hidden="true" />
              {stateQuality}
            </span>
          )}
        </div>

        <div className="flex items-center gap-3 text-xs tabular-nums">
          <div className="text-right">
            <span className="text-[#9CA3AF]">Active: </span>
            <span className="font-semibold text-[#F3F4F6]">
              {activeCount === null || activeCount === undefined
                ? "Unavailable"
                : activeCount}
            </span>
            {showDownedSplit && (
              <span className="ml-2 text-amber-300">
                (Surviving: {survivingCount})
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-expanded={!collapsed}
            aria-label={`${collapsed ? "Expand" : "Collapse"} ${team.name} roster`}
            className="rounded border border-[#262D3B] bg-[#1B202A] p-1 text-[#9CA3AF] hover:text-white lg:hidden"
          >
            {collapsed ? (
              <ChevronDown className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronUp className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {!collapsed && (
        <div className="mt-3 space-y-2">
          <div className="flex items-center justify-between text-[11px] text-[#9CA3AF]">
            <span>Starting Equipment (Weapon + Armor)</span>
            <span className="font-mono tabular-nums text-[#D1D5DB]">
              {teamEquipmentValue === null || teamEquipmentValue === undefined
                ? "Team total unavailable"
                : `${teamEquipmentValue.toLocaleString()} cr`}
              {valuationMethod === "DERIVED_WEAPON_PLUS_ARMOR" ? " · Excl. utility" : ""}
            </span>
          </div>

          <ul className="space-y-1.5">
            {players.map((player) => {
              const lState: PlayerLifeState =
                playerStates[player.player_id] ?? "UNKNOWN";
              const badge = lifeStateBadge(lState);
              const BadgeIcon = badge.Icon;
              const lo = loadoutsByPlayer.get(player.player_id);
              const isElim = lState === "ELIMINATED";

              return (
                <li
                  key={player.player_id}
                  className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 transition-colors ${
                    isElim
                      ? "border-[#1F2532] bg-[#0E1118] opacity-70"
                      : "border-[#262D3B] bg-[#1B202A]"
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span
                        className={`truncate text-sm font-medium ${
                          isElim ? "text-[#9CA3AF] line-through" : "text-[#F3F4F6]"
                        }`}
                      >
                        {player.display_name}
                      </span>
                      {player.agent_name && (
                        <span className="rounded bg-[#0B0D12] px-1.5 py-0.5 text-[10px] text-[#9CA3AF]">
                          {player.agent_name}
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 truncate text-xs text-[#9CA3AF] tabular-nums">
                      Start:{" "}
                      {lo
                        ? `${lo.primary_weapon_name ?? "No primary"}${
                            lo.armor_name && lo.armor_name !== "NONE"
                              ? ` · ${lo.armor_name.replaceAll("_", " ")}`
                              : ""
                          }${
                            lo.equipment_value !== null &&
                            lo.equipment_value !== undefined
                              ? ` (${lo.equipment_value.toLocaleString()} cr)`
                              : " (Value unavailable)"
                          }`
                        : "Loadout unavailable"}
                    </p>
                  </div>

                  <span
                    className={`inline-flex shrink-0 items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold tracking-wider ${badge.cls}`}
                  >
                    <BadgeIcon className="h-3 w-3" aria-hidden="true" />
                    {badge.label}
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}

export function TeamPanels({ matchDetail, state }: TeamPanelsProps) {
  const teamA = matchDetail.teams[0];
  const teamB = matchDetail.teams[1] ?? matchDetail.teams[0];
  const roster = state.roundStart?.players ?? matchDetail.roster;

  const teamAPlayers = roster.filter((p) => p.team_id === teamA.team_id);
  const teamBPlayers = roster.filter((p) => p.team_id === teamB.team_id);

  const loadoutsByPlayer = new Map<string, PlayerStartLoadoutDto>();
  for (const lo of state.roundStart?.start_loadouts ?? []) {
    loadoutsByPlayer.set(lo.player_id, lo);
  }

  const eqByTeam = new Map(
    (state.roundStart?.team_equipment ?? []).map((te) => [te.team_id, te])
  );

  return (
    <section
      aria-label="Team rosters and authoritative player states"
      className="grid grid-cols-1 gap-4 lg:grid-cols-2"
    >
      <SingleTeamCard
        team={teamA}
        accentHex="#2DD4BF"
        players={teamAPlayers}
        loadoutsByPlayer={loadoutsByPlayer}
        playerStates={state.currentPlayerStates}
        activeCount={state.currentActiveCounts[teamA.team_id]}
        survivingCount={state.currentSurvivingCounts[teamA.team_id]}
        teamEquipmentValue={eqByTeam.get(teamA.team_id)?.equipment_value}
        valuationMethod={eqByTeam.get(teamA.team_id)?.valuation_method}
        stateQuality={state.currentStateQuality}
      />
      <SingleTeamCard
        team={teamB}
        accentHex="#38BDF8"
        players={teamBPlayers}
        loadoutsByPlayer={loadoutsByPlayer}
        playerStates={state.currentPlayerStates}
        activeCount={state.currentActiveCounts[teamB.team_id]}
        survivingCount={state.currentSurvivingCounts[teamB.team_id]}
        teamEquipmentValue={eqByTeam.get(teamB.team_id)?.equipment_value}
        valuationMethod={eqByTeam.get(teamB.team_id)?.valuation_method}
        stateQuality={state.currentStateQuality}
      />
    </section>
  );
}
