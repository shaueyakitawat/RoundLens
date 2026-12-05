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
  Radio,
  ShieldAlert,
} from "lucide-react";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClaySectionHeading } from "@/components/ui/ClaySectionHeading";
import { formatEventTime } from "@/lib/formatting/presentation";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { ReplayEventDto } from "@/types/api";

interface ObjectiveAndFeedProps {
  state: ReplayMachineState;
}

function getObjectiveChip(
  status: string,
  site: string | null | undefined
): {
  label: string;
  tone: "neutral" | "brand" | "positive" | "warning" | "error";
  detail: string;
  Icon: typeof Bomb;
} {
  const siteSuffix = site ? ` · Site ${site}` : "";
  switch (status) {
    case "PLANTING":
      return {
        label: `Planting Spike${siteSuffix}`,
        tone: "warning",
        detail: "Planting in progress — spike is not yet active.",
        Icon: Bomb,
      };
    case "PLANTED":
      return {
        label: `Spike Planted${siteSuffix}`,
        tone: "warning",
        detail: "Post-plant active — defenders must eliminate attackers or complete defusal.",
        Icon: Bomb,
      };
    case "DEFUSING":
      return {
        label: `Defuse attempt — not completed${siteSuffix}`,
        tone: "warning",
        detail: "Defuse started, not yet finalized; outcome remains contested.",
        Icon: ShieldAlert,
      };
    case "DEFUSED":
      return {
        label: `Spike Defused${siteSuffix}`,
        tone: "positive",
        detail: "Defending team completed spike defusal cleanly.",
        Icon: CheckCircle2,
      };
    case "DETONATED":
      return {
        label: `Spike Detonated${siteSuffix}`,
        tone: "error",
        detail: "Attacking team held post-plant control through detonation.",
        Icon: Flame,
      };
    case "NOT_PLANTED":
    default:
      return {
        label: "No Spike Plant",
        tone: "neutral",
        detail: "Pre-plant skirmish — spike has not been planted.",
        Icon: Bomb,
      };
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
        iconBg: "bg-[#F9DCE5] text-[#B53B59]",
      };
    case "PLAYER_REVIVED":
    case "ABILITY_REVIVE":
      return {
        title: `${actor} revived ${target}`,
        detail: "Player returned to active play",
        Icon: HeartHandshake,
        iconBg: "bg-[#C7F1E2] text-[#175F4A]",
      };
    case "PLAYER_DOWNED":
      return {
        title: `${target} downed${ev.actor_name || ev.actor_player_id ? ` by ${actor}` : ""}`,
        detail: "Temporary downed state (surviving, not active)",
        Icon: HeartPulse,
        iconBg: "bg-[#FAE1AF] text-[#7A4C0E]",
      };
    case "PLAYER_RECOVERED":
      return {
        title: `${target} recovered`,
        detail: "Returned to active play",
        Icon: HeartHandshake,
        iconBg: "bg-[#C7F1E2] text-[#175F4A]",
      };
    case "SPIKE_PLANT_STARTED":
      return {
        title: `${actor} started planting the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Bomb,
        iconBg: "bg-[#FAE1AF] text-[#7A4C0E]",
      };
    case "SPIKE_PLANTED":
      return {
        title: `${actor} planted the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Flame,
        iconBg: "bg-[#F9DCE5] text-[#B53B59]",
      };
    case "SPIKE_DEFUSE_STARTED":
      return {
        title: `${actor} started defusing (attempt)`,
        detail: ev.site ? `Site ${ev.site} · Defuse attempt — not completed` : "Defuse attempt — not completed",
        Icon: ShieldAlert,
        iconBg: "bg-[#FAE1AF] text-[#7A4C0E]",
      };
    case "SPIKE_DEFUSE_STOPPED":
      return {
        title: `${actor} stopped defusing`,
        detail: "Spike remains planted",
        Icon: ShieldAlert,
        iconBg: "bg-[#EAE5F5] text-[#615D78]",
      };
    case "SPIKE_DEFUSED":
      return {
        title: `${actor} defused the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: CheckCircle2,
        iconBg: "bg-[#C7F1E2] text-[#175F4A]",
      };
    case "SPIKE_DETONATED":
      return {
        title: "Spike detonated",
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Flame,
        iconBg: "bg-[#F9DCE5] text-[#B53B59]",
      };
    case "ROUND_DECIDED":
      return {
        title: "Round decided",
        detail: "Competitive phase concluded",
        Icon: Activity,
        iconBg: "bg-[#E4DCFF] text-[#4F32B3]",
      };
    default:
      return {
        title: ev.event_type.replaceAll("_", " "),
        detail: null,
        Icon: Activity,
        iconBg: "bg-[#F2EFFC] text-[#7856E8]",
      };
  }
}

export function ObjectiveAndFeed({ state }: ObjectiveAndFeedProps) {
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

  return (
    <section
      aria-label="Objective status and chronological event feed"
      className="grid gap-4 md:grid-cols-[minmax(0,0.42fr)_minmax(0,0.58fr)]"
    >
      {/* Objective Status Capsule */}
      <ClayCard variant="surface" padding="md" className="flex flex-col justify-between gap-3">
        <div>
          <ClaySectionHeading
            eyebrow="Spike State"
            title="Objective Status"
            action={<Radio className="h-4 w-4 text-[#7856E8]" aria-hidden="true" />}
          />

          <div className="mt-3">
            <ClayChip tone={objMeta.tone}>
              <ObjectiveIcon className="h-3 w-3" aria-hidden="true" />
              <span>{objMeta.label}</span>
            </ClayChip>
          </div>

          <p className="mt-2.5 text-xs leading-relaxed text-[#615D78]">{objMeta.detail}</p>
        </div>

        <div className="rounded-[16px] bg-[#ECE8F7] px-3 py-2 text-[11px] text-[#615D78] shadow-[inset_0_1.5px_3px_rgba(95,86,138,0.16)]">
          <div className="flex items-center justify-between font-medium">
            <span>State quality</span>
            <span className="font-mono font-bold text-[#24233B]">
              {state.currentStateQuality}
            </span>
          </div>
        </div>
      </ClayCard>

      {/* Chronological Event Feed Rail */}
      <ClayCard variant="surface" padding="md">
        <ClaySectionHeading
          eyebrow="Timeline"
          title="Chronological Event Feed"
          action={
            <span className="font-mono text-xs font-semibold text-[#6C6684] tabular-nums">
              {revealedEvents.length} / {state.totalCompetitiveEvents} shown
            </span>
          }
        />

        <div className="clay-recessed clay-scroll mt-3 max-h-[268px] overflow-y-auto p-2.5">
          {revealedEvents.length === 0 ? (
            <div className="flex min-h-[120px] items-center justify-center px-3 text-center text-xs text-[#6C6684]">
              Press Start Replay or step the timeline slider to reveal round events.
            </div>
          ) : (
            <ol ref={feedRef} className="space-y-2">
              {revealedEvents.map((event) => {
                const isHighlighted = state.highlightedEventId === event.event_id;
                const desc = describeEvent(event);
                const EventGlyph = desc.Icon;
                return (
                  <li
                    key={event.event_id}
                    data-event-id={event.event_id}
                    className={`rounded-[15px] border px-3 py-2 transition-all duration-150 ${
                      isHighlighted
                        ? "border-[#7856E8] bg-[#F4F0FF] ring-2 ring-[#7856E8]/35 shadow-[0_8px_18px_-8px_rgba(120,86,232,0.35)]"
                        : "border-white/90 bg-white/95 shadow-[0_5px_12px_-8px_rgba(56,48,96,0.18)]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex min-w-0 items-start gap-2">
                        <span
                          className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${desc.iconBg}`}
                        >
                          <EventGlyph className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        <div className="min-w-0">
                          <div className="text-xs font-bold text-[#24233B]">{desc.title}</div>
                          {desc.detail ? (
                            <div className="text-[11px] text-[#615D78]">{desc.detail}</div>
                          ) : null}
                        </div>
                      </div>
                      <span className="shrink-0 font-mono text-[11px] font-semibold text-[#6C6684] tabular-nums">
                        {formatEventTime(
                          event.elapsed_seconds,
                          event.sequence_index,
                          state.timingMode
                        )}
                      </span>
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </div>
      </ClayCard>
    </section>
  );
}
