"use client";

import {
  Activity,
  Bomb,
  CheckCircle2,
  Flame,
  HeartHandshake,
  HeartPulse,
  Info,
  ShieldAlert,
  Swords,
} from "lucide-react";
import { useEffect, useRef } from "react";
import { formatElapsedTime } from "@/lib/replay/timing";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { ReplayEventDto, SpikeObjectiveState } from "@/types/api";

interface ObjectiveAndFeedProps {
  state: ReplayMachineState;
}

function objectiveMeta(status: SpikeObjectiveState) {
  switch (status) {
    case "NOT_PLANTED":
      return {
        label: "Spike Not Planted",
        cls: "border-[#262D3B] bg-[#1B202A] text-[#D1D5DB]",
        Icon: Bomb,
      };
    case "PLANTING":
      return {
        label: "Planting Spike",
        cls: "border-amber-500/40 bg-amber-500/15 text-amber-200",
        Icon: Bomb,
      };
    case "PLANTED":
      return {
        label: "Spike Planted",
        cls: "border-[#FF4655]/50 bg-[#FF4655]/15 text-[#FF8A93]",
        Icon: Flame,
      };
    case "DEFUSING":
      return {
        label: "Defuse Attempt In Progress",
        cls: "border-sky-500/40 bg-sky-500/15 text-sky-200",
        Icon: ShieldAlert,
      };
    case "DEFUSED":
      return {
        label: "Spike Defused",
        cls: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
        Icon: CheckCircle2,
      };
    case "DETONATED":
      return {
        label: "Spike Detonated",
        cls: "border-[#FF4655]/50 bg-[#FF4655]/15 text-[#FF8A93]",
        Icon: Flame,
      };
    default:
      return {
        label: "Objective Unknown",
        cls: "border-[#262D3B] bg-[#1B202A] text-[#9CA3AF]",
        Icon: Bomb,
      };
  }
}

function describeEvent(ev: ReplayEventDto): {
  title: string;
  detail: string | null;
  Icon: typeof Swords;
  accent: string;
} {
  const actor = ev.actor_name ?? ev.actor_player_id ?? "Unknown";
  const target = ev.target_name ?? ev.target_player_id ?? "Unknown";

  switch (ev.event_type) {
    case "KILL":
      return {
        title: `${actor} eliminated ${target}`,
        detail: ev.weapon_name ? `Weapon: ${ev.weapon_name}` : null,
        Icon: Swords,
        accent: "text-[#FF8A93]",
      };
    case "PLAYER_REVIVED":
      return {
        title: `${actor} revived ${target}`,
        detail: "Player returned to active play",
        Icon: HeartHandshake,
        accent: "text-emerald-300",
      };
    case "PLAYER_DOWNED":
      return {
        title: `${target} downed${ev.actor_name || ev.actor_player_id ? ` by ${actor}` : ""}`,
        detail: "Temporary downed state (surviving, not active)",
        Icon: HeartPulse,
        accent: "text-amber-300",
      };
    case "PLAYER_RECOVERED":
      return {
        title: `${target} recovered`,
        detail: "Returned to active play",
        Icon: HeartHandshake,
        accent: "text-emerald-300",
      };
    case "SPIKE_PLANT_STARTED":
      return {
        title: `${actor} started planting the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Bomb,
        accent: "text-amber-200",
      };
    case "SPIKE_PLANTED":
      return {
        title: `${actor} planted the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Flame,
        accent: "text-[#FF8A93]",
      };
    case "SPIKE_DEFUSE_STARTED":
      return {
        title: `${actor} started defusing (attempt)`,
        detail: ev.site ? `Site ${ev.site}` : "Defuse attempt — not completed",
        Icon: ShieldAlert,
        accent: "text-sky-300",
      };
    case "SPIKE_DEFUSE_STOPPED":
      return {
        title: `${actor} stopped defusing`,
        detail: "Spike remains planted",
        Icon: ShieldAlert,
        accent: "text-[#9CA3AF]",
      };
    case "SPIKE_DEFUSED":
      return {
        title: `${actor} defused the spike`,
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: CheckCircle2,
        accent: "text-emerald-300",
      };
    case "SPIKE_DETONATED":
      return {
        title: "Spike detonated",
        detail: ev.site ? `Site ${ev.site}` : null,
        Icon: Flame,
        accent: "text-[#FF8A93]",
      };
    case "ROUND_DECIDED":
      return {
        title: "Round decided",
        detail: "Competitive phase concluded",
        Icon: Activity,
        accent: "text-[#D1D5DB]",
      };
    default:
      return {
        title: ev.event_type.replaceAll("_", " "),
        detail: null,
        Icon: Activity,
        accent: "text-[#9CA3AF]",
      };
  }
}

export function ObjectiveAndFeed({ state }: ObjectiveAndFeedProps) {
  const objMeta = objectiveMeta(state.objectiveContext.status);
  const ObjIcon = objMeta.Icon;
  const feedRef = useRef<HTMLOListElement | null>(null);

  useEffect(() => {
    if (!state.highlightedEventId || !feedRef.current) return;
    const el = feedRef.current.querySelector<HTMLElement>(
      `[data-event-id="${CSS.escape(state.highlightedEventId)}"]`
    );
    if (el && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }, [state.highlightedEventId]);

  return (
    <section
      aria-label="Objective status and chronological event feed"
      className="grid grid-cols-1 gap-4 lg:grid-cols-3"
    >
      {/* Objective Panel */}
      <div className="rounded-xl border border-[#262D3B] bg-[#141820] p-4">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[#9CA3AF]">
          Objective Status
        </h2>
        <div
          className={`mt-3 flex items-center gap-3 rounded-lg border p-3 ${objMeta.cls}`}
        >
          <ObjIcon className="h-5 w-5 shrink-0" aria-hidden="true" />
          <div>
            <p className="text-sm font-semibold">{objMeta.label}</p>
            {state.objectiveContext.site && (
              <p className="text-xs opacity-90">Site {state.objectiveContext.site}</p>
            )}
          </div>
        </div>

        {state.roundLimitations.length > 0 && (
          <div className="mt-4 rounded-lg border border-[#262D3B] bg-[#0B0D12] p-3">
            <div className="flex items-center gap-1.5 text-xs font-medium text-[#D1D5DB]">
              <Info className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
              <span>Data Notes (At Current Cursor)</span>
            </div>
            <ul className="mt-1.5 space-y-1 text-xs text-[#9CA3AF]">
              {state.roundLimitations.map((note) => (
                <li key={note}>• {note}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Chronological Event Feed */}
      <div className="rounded-xl border border-[#262D3B] bg-[#141820] p-4 lg:col-span-2">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#9CA3AF]">
            Chronological Event Feed
          </h2>
          <span className="font-mono text-xs text-[#9CA3AF] tabular-nums">
            {state.events.length} / {state.totalCompetitiveEvents} shown
          </span>
        </div>

        {state.events.length === 0 ? (
          <div className="mt-3 rounded-lg border border-dashed border-[#262D3B] bg-[#0B0D12] p-6 text-center text-sm text-[#9CA3AF]">
            {state.lifecycle === "READY"
              ? "Pre-round state loaded (cursor 0). Press Play to start round replay."
              : "No competitive events recorded yet at cursor 0."}
          </div>
        ) : (
          <ol ref={feedRef} className="mt-3 max-h-72 space-y-1.5 overflow-y-auto pr-1">
            {state.events.map((ev) => {
              const meta = describeEvent(ev);
              const EvIcon = meta.Icon;
              const isHighlighted = state.highlightedEventId === ev.event_id;
              return (
                <li
                  key={ev.event_id}
                  data-event-id={ev.event_id}
                  className={`flex items-start justify-between gap-3 rounded-lg border px-3 py-2 text-sm transition-colors ${
                    isHighlighted
                      ? "border-[#FF4655] bg-[#FF4655]/15"
                      : "border-[#262D3B] bg-[#1B202A]"
                  }`}
                >
                  <div className="flex min-w-0 items-start gap-2.5">
                    <EvIcon
                      className={`mt-0.5 h-4 w-4 shrink-0 ${meta.accent}`}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="truncate font-medium text-[#F3F4F6]">
                        {meta.title}
                      </p>
                      {meta.detail && (
                        <p className="text-xs text-[#9CA3AF]">{meta.detail}</p>
                      )}
                    </div>
                  </div>
                  <span className="shrink-0 font-mono text-xs text-[#9CA3AF] tabular-nums">
                    {formatElapsedTime(ev.elapsed_seconds, state.timingMode)}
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
