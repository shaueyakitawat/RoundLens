"use client";

import { useEffect, useRef } from "react";
import {
  Activity,
  Bomb,
  CheckCircle2,
  Crosshair,
  Flame,
  HeartHandshake,
  HeartPulse,
  ShieldAlert,
} from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import { formatEventTime, getTeamPalette } from "@/lib/formatting/presentation";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { ReplayEventDto, TeamDto } from "@/types/api";

interface ObjectiveAndFeedProps {
  state: ReplayMachineState;
  teams?: TeamDto[];
  playerTeamById?: Record<string, string>;
}

function getObjectiveChip(
  status: string,
  site: string | null | undefined
): {
  label: string;
  tone: "neutral" | "brand" | "positive" | "warning" | "error";
  Icon: typeof Bomb;
} {
  const siteSuffix = site ? ` · Site ${site}` : "";
  switch (status) {
    case "PLANTING":
      return { label: `Planting spike${siteSuffix}`, tone: "warning", Icon: Bomb };
    case "PLANTED":
      return { label: `Spike planted${siteSuffix}`, tone: "warning", Icon: Bomb };
    case "DEFUSING":
      return {
        label: `Defuse attempt — not completed${siteSuffix}`,
        tone: "warning",
        Icon: ShieldAlert,
      };
    case "DEFUSED":
      return { label: `Spike defused${siteSuffix}`, tone: "positive", Icon: CheckCircle2 };
    case "DETONATED":
      return { label: `Spike detonated${siteSuffix}`, tone: "error", Icon: Flame };
    case "NOT_PLANTED":
    default:
      return { label: "No spike plant", tone: "neutral", Icon: Bomb };
  }
}

function describeEvent(ev: ReplayEventDto): {
  title: string;
  detail: string | null;
  Icon: typeof Activity;
  iconBg: string;
} {
  const actor = ev.actor_name ?? ev.actor_player_id ?? "Unknown";
  const target = ev.target_name ?? ev.target_player_id ?? "Unknown";

  switch (ev.event_type) {
    case "KILL":
      return {
        title: `${actor} eliminated ${target}`,
        detail: ev.weapon_name ? `Weapon: ${ev.weapon_name}` : null,
        Icon: Crosshair,
        iconBg: "bg-[#FBE5E8] text-[#96334B]",
      };
    case "PLAYER_REVIVED":
    case "ABILITY_REVIVE":
      return {
        title: `${actor} revived ${target}`,
        detail: "Returned to active play",
        Icon: HeartHandshake,
        iconBg: "bg-[#E1F4EC] text-[#185941]",
      };
    case "PLAYER_DOWNED":
      return {
        title: `${target} downed${ev.actor_name || ev.actor_player_id ? ` by ${actor}` : ""}`,
        detail: "Temporary downed state (surviving)",
        Icon: HeartPulse,
        iconBg: "bg-[#F9EFE0] text-[#785319]",
      };
    case "PLAYER_RECOVERED":
      return {
        title: `${target} recovered`,
        detail: "Returned to active play",
        Icon: HeartHandshake,
        iconBg: "bg-[#E1F4EC] text-[#185941]",
      };
    case "SPIKE_PLANT_STARTED":
      return {
        title: `${actor} started planting the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Bomb,
        iconBg: "bg-[#F9EFE0] text-[#785319]",
      };
    case "SPIKE_PLANTED":
      return {
        title: `${actor} planted the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Flame,
        iconBg: "bg-[#FBE5E8] text-[#96334B]",
      };
    case "SPIKE_DEFUSE_STARTED":
      return {
        title: `${actor} started defusing (attempt)`,
        detail: ev.site
          ? `Site ${ev.site} · Defuse attempt — not completed`
          : "Defuse attempt — not completed",
        Icon: ShieldAlert,
        iconBg: "bg-[#F9EFE0] text-[#785319]",
      };
    case "SPIKE_DEFUSE_STOPPED":
      return {
        title: `${actor} stopped defusing`,
        detail: "Spike remains planted",
        Icon: ShieldAlert,
        iconBg: "bg-[#EAEBE7] text-[#555B66]",
      };
    case "SPIKE_DEFUSED":
      return {
        title: `${actor} defused the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: CheckCircle2,
        iconBg: "bg-[#E1F4EC] text-[#185941]",
      };
    case "SPIKE_DETONATED":
      return {
        title: "Spike detonated",
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Flame,
        iconBg: "bg-[#FBE5E8] text-[#96334B]",
      };
    case "ROUND_DECIDED":
      return {
        title: "Round decided",
        detail: "Competitive phase concluded",
        Icon: Activity,
        iconBg: "bg-[#ECE8FF] text-[#4C35B8]",
      };
    default:
      return {
        title: ev.event_type.replaceAll("_", " ").toLowerCase(),
        detail: null,
        Icon: Activity,
        iconBg: "bg-[#F8F8F6] text-[#555B66]",
      };
  }
}

export function ObjectiveAndFeed({
  state,
  teams = [],
  playerTeamById = {},
}: ObjectiveAndFeedProps) {
  const feedRef = useRef<HTMLOListElement | null>(null);
  const revealedEvents = state.events;
  const objMeta = getObjectiveChip(state.objectiveContext.status, state.objectiveContext.site);
  const ObjectiveIcon = objMeta.Icon;

  useEffect(() => {
    if (!state.highlightedEventId || !feedRef.current) {
      return;
    }
    const target = feedRef.current.querySelector<HTMLElement>(
      `[data-event-id="${CSS.escape(state.highlightedEventId)}"]`
    );
    if (target && typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [state.highlightedEventId]);

  const resolveActorTeamAccent = (ev: ReplayEventDto): string | null => {
    const tId = ev.team_id ?? (ev.actor_player_id ? playerTeamById[ev.actor_player_id] : null);
    if (!tId || teams.length === 0) return null;
    const idx = teams.findIndex((t) => t.team_id === tId);
    if (idx < 0) return null;
    return getTeamPalette(teams[idx], idx).accentHex;
  };

  return (
    <section aria-label="Objective status and round events" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base font-bold text-[#20232D] sm:text-lg">
          Round events
        </h2>
        <span className="font-mono text-xs text-[#555B66] tabular-nums">
          {revealedEvents.length} / {state.totalCompetitiveEvents} shown
        </span>
      </div>

      <div className="clay-card overflow-hidden">
        {/* Compact Objective Summary Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E3E4E0] bg-[#F8F8F6] px-4 py-2.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#555B66]">
            <span>Objective</span>
            <ClayChip tone={objMeta.tone}>
              <ObjectiveIcon className="h-3 w-3" aria-hidden="true" />
              <span>{objMeta.label}</span>
            </ClayChip>
          </div>
          <span className="text-xs text-[#737985]">State: {state.currentStateQuality}</span>
        </div>

        {/* Clean Event List */}
        {revealedEvents.length === 0 ? (
          <div className="px-4 py-8 text-center text-sm text-[#555B66]">
            Round events will appear when playback begins.
          </div>
        ) : (
          <ol
            ref={feedRef}
            className="clay-scroll max-h-[380px] divide-y divide-[#ECECE8] overflow-y-auto"
          >
            {revealedEvents.map((event) => {
              const isHighlighted = state.highlightedEventId === event.event_id;
              const desc = describeEvent(event);
              const EventGlyph = desc.Icon;
              const teamAccent = resolveActorTeamAccent(event);

              return (
                <li
                  key={event.event_id}
                  data-event-id={event.event_id}
                  className={`flex items-start justify-between gap-3 px-4 py-2.5 transition-colors ${
                    isHighlighted
                      ? "bg-[#ECE8FF]/75 ring-2 ring-inset ring-[#6850DA]"
                      : "bg-white hover:bg-[#F8F8F6]"
                  }`}
                >
                  <div className="flex min-w-0 items-start gap-2.5">
                    <span
                      className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${desc.iconBg}`}
                    >
                      <EventGlyph className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 text-sm font-medium text-[#20232D]">
                        {teamAccent ? (
                          <span
                            aria-hidden="true"
                            className="h-2 w-2 shrink-0 rounded-full"
                            style={{ backgroundColor: teamAccent }}
                          />
                        ) : null}
                        <span className="truncate sm:whitespace-normal">{desc.title}</span>
                      </div>
                      {desc.detail ? (
                        <div className="text-xs leading-relaxed text-[#555B66]">{desc.detail}</div>
                      ) : null}
                    </div>
                  </div>
                  <span className="shrink-0 font-mono text-xs text-[#555B66] tabular-nums">
                    {formatEventTime(
                      event.elapsed_seconds,
                      event.sequence_index,
                      state.timingMode
                    )}
                  </span>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </section>
  );
}
