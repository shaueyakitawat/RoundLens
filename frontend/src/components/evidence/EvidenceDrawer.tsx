"use client";

import { CheckCircle2, Crosshair, Info, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { formatContextualFact } from "@/lib/formatting/evidence";
import { formatElapsedTime } from "@/lib/replay/timing";
import type { ReplayMachineState } from "@/lib/replay/stateMachine";
import type { MatchDetailDto } from "@/types/api";

interface EvidenceDrawerProps {
  matchDetail: MatchDetailDto;
  state: ReplayMachineState;
  onClose: () => void;
  onHighlightEvent: (eventId: string | null) => void;
}

export function EvidenceDrawer({
  matchDetail,
  state,
  onClose,
  onHighlightEvent,
}: EvidenceDrawerProps) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!state.isEvidenceOpen) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusable = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
          )
        ).filter((el) => !el.hasAttribute("disabled"));
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = prevOverflow;
      previousFocusRef.current?.focus();
    };
  }, [onClose, state.isEvidenceOpen]);

  if (!state.isEvidenceOpen || !state.completedAnalysis) {
    return null;
  }

  const analysis = state.completedAnalysis;
  const explanation = state.explanation;
  const citedFactIds = new Set(explanation?.supporting_fact_ids ?? []);
  const players = state.roundStart?.players ?? matchDetail.roster;
  const eventsById = new Map(state.events.map((e) => [e.event_id, e]));

  const sortedFacts = [...analysis.contextual_facts].sort((a, b) => {
    const aCited = citedFactIds.has(a.fact_id) ? 0 : 1;
    const bCited = citedFactIds.has(b.fact_id) ? 0 : 1;
    return aCited - bCited;
  });

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-drawer-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        className="flex h-full w-full max-w-xl flex-col border-l border-[#262D3B] bg-[#141820] shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#262D3B] p-4 sm:p-5">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#FF4655]">
              Evidence Audit · Round {state.roundNumber}
            </p>
            <h2
              id="evidence-drawer-title"
              className="mt-0.5 text-base font-semibold text-[#F3F4F6]"
            >
              Why should I trust this explanation?
            </h2>
            <p className="mt-1 text-xs text-[#9CA3AF]">
              Source: {analysis.source_label} · Observed events separated from deterministic derivations.
            </p>
          </div>

          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close evidence drawer"
            className="rounded-md border border-[#262D3B] bg-[#1B202A] p-1.5 text-[#D1D5DB] hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-4 sm:p-5">
          {sortedFacts.map((fact) => {
            const formatted = formatContextualFact(fact, matchDetail.teams, players);
            const isCited = citedFactIds.has(fact.fact_id);

            return (
              <article
                key={fact.fact_id}
                className={`rounded-xl border p-4 ${
                  isCited
                    ? "border-[#FF4655]/45 bg-[#1B202A]"
                    : "border-[#262D3B] bg-[#0B0D12]"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-[#F3F4F6]">
                    {formatted.title}
                  </h3>
                  <div className="flex items-center gap-1.5">
                    {isCited && (
                      <span className="inline-flex items-center gap-1 rounded bg-[#FF4655]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#FF8A93]">
                        <CheckCircle2 className="h-2.5 w-2.5" aria-hidden="true" />
                        Cited
                      </span>
                    )}
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
                        fact.evidence_status === "OBSERVED"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-sky-500/15 text-sky-300"
                      }`}
                    >
                      {fact.evidence_status}
                    </span>
                  </div>
                </div>

                <p className="mt-2 text-sm text-[#D1D5DB]">{formatted.summary}</p>

                {formatted.metrics.length > 0 && (
                  <dl className="mt-2.5 flex flex-wrap gap-2">
                    {formatted.metrics.map((m) => (
                      <div
                        key={`${m.label}-${m.value}`}
                        className="rounded border border-[#262D3B] bg-[#141820] px-2.5 py-1 text-xs tabular-nums"
                      >
                        <dt className="inline text-[#9CA3AF]">{m.label}: </dt>
                        <dd className="inline font-medium text-[#F3F4F6]">{m.value}</dd>
                      </div>
                    ))}
                  </dl>
                )}

                {fact.supporting_event_ids.length > 0 && (
                  <div className="mt-3 space-y-1">
                    <p className="text-[11px] font-medium text-[#9CA3AF]">
                      Supporting Events (click to highlight in feed):
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {fact.supporting_event_ids.map((evId) => {
                        const ev = eventsById.get(evId);
                        if (!ev) {
                          return (
                            <span
                              key={evId}
                              className="inline-flex items-center gap-1 rounded border border-[#262D3B] bg-[#0B0D12] px-2 py-1 font-mono text-[11px] text-[#6B7280]"
                            >
                              Unavailable reference ({evId})
                            </span>
                          );
                        }
                        const active = state.highlightedEventId === evId;
                        return (
                          <button
                            key={evId}
                            type="button"
                            onClick={() => {
                              onHighlightEvent(active ? null : evId);
                            }}
                            className={`inline-flex items-center gap-1 rounded border px-2 py-1 font-mono text-[11px] tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655] ${
                              active
                                ? "border-[#FF4655] bg-[#FF4655]/20 text-white"
                                : "border-[#262D3B] bg-[#141820] text-[#D1D5DB] hover:border-[#FF4655]/50"
                            }`}
                          >
                            <Crosshair className="h-3 w-3" aria-hidden="true" />
                            {`${ev.event_type} · ${formatElapsedTime(
                              ev.elapsed_seconds,
                              state.timingMode
                            )}`}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                <p className="mt-2.5 text-[11px] text-[#9CA3AF]">
                  Method: <span className="font-mono">{fact.derivation_method}</span>
                </p>

                {fact.limitations.length > 0 && (
                  <p className="mt-1 text-[11px] text-amber-200/90">
                    Limitation: {fact.limitations.join(" ")}
                  </p>
                )}
              </article>
            );
          })}

          {analysis.limitations.length > 0 && (
            <div className="rounded-lg border border-[#262D3B] bg-[#0B0D12] p-3 text-xs text-[#9CA3AF]">
              <div className="flex items-center gap-1.5 font-medium text-[#D1D5DB]">
                <Info className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
                <span>Round Evidence Limitations</span>
              </div>
              <ul className="mt-1.5 space-y-1">
                {analysis.limitations.map((lim) => (
                  <li key={lim}>• {lim}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
