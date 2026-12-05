"use client";

import { useEffect, useRef } from "react";
import { AlertTriangle, CheckCircle2, Crosshair, FileSearch, X } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayIconButton } from "@/components/ui/ClayIconButton";
import { formatContextualFact } from "@/lib/formatting/evidence";
import { formatEventTime } from "@/lib/formatting/presentation";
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
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!state.isEvidenceOpen) {
      return;
    }

    previousFocusRef.current = document.activeElement as HTMLElement | null;
    closeButtonRef.current?.focus();

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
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
  const citedEventIds = explanation?.supporting_event_ids ?? [];
  const players = state.roundStart?.players ?? matchDetail.roster;
  const eventsById = new Map(state.events.map((e) => [e.event_id, e]));

  const sortedFacts = [...analysis.contextual_facts].sort((a, b) => {
    const aCited = citedFactIds.has(a.fact_id) ? 0 : 1;
    const bCited = citedFactIds.has(b.fact_id) ? 0 : 1;
    return aCited - bCited;
  });

  const factLinkedEventIds = new Set(sortedFacts.flatMap((f) => f.supporting_event_ids));
  const extraCitedEventIds = citedEventIds.filter((id) => !factLinkedEventIds.has(id));

  const allLimitations = Array.from(
    new Set([
      ...(analysis.limitations ?? []),
      ...(state.roundStart?.limitations ?? []),
      ...(explanation?.uncertainty_notice ? [explanation.uncertainty_notice] : []),
    ])
  );

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#20232D]/45 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-drawer-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="clay-scroll flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-[#E3E4E0] bg-[#F8F8F6] p-5 shadow-2xl sm:p-6">
        {/* Drawer Header */}
        <div className="flex items-start justify-between gap-3 border-b border-[#E3E4E0] pb-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px] bg-[#ECE8FF] text-[#4C35B8]">
              <FileSearch className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <span className="text-xs font-semibold text-[#6850DA]">
                Supporting evidence · Round {state.roundNumber}
              </span>
              <h2
                id="evidence-drawer-title"
                className="mt-0.5 font-display text-lg font-extrabold tracking-tight text-[#20232D]"
              >
                What supports this explanation?
              </h2>
              <p className="mt-1 text-xs text-[#555B66]">
                Observed match events separated cleanly from deterministic derivations.
              </p>
            </div>
          </div>

          <ClayIconButton
            ref={closeButtonRef}
            size="md"
            aria-label="Close evidence drawer"
            onClick={onClose}
            className="shrink-0"
          >
            <X className="h-4 w-4 text-[#20232D]" />
          </ClayIconButton>
        </div>

        {/* Explanation Context */}
        {explanation?.headline ? (
          <div className="mt-4 rounded-[14px] border border-[#E3E4E0] bg-white p-3.5 text-sm">
            <div className="font-display font-bold text-[#20232D]">{explanation.headline}</div>
            <div className="mt-1 text-xs text-[#555B66]">
              Source: {analysis.source_label} ·{" "}
              {explanation.generation_source === "AI_NARRATIVE_PLAN"
                ? "AI-planned narrative"
                : "Deterministic fallback"}
            </div>
          </div>
        ) : null}

        {/* Key Supporting Facts */}
        <div className="mt-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-[#20232D]">
              Key supporting facts ({sortedFacts.length})
            </h3>
            <span className="text-xs text-[#555B66]">Click a linked event to locate</span>
          </div>

          {sortedFacts.length === 0 ? (
            <div className="rounded-[14px] border border-[#E3E4E0] bg-white p-4 text-sm text-[#555B66]">
              No structured contextual facts were generated for this round.
            </div>
          ) : (
            <div className="space-y-3">
              {sortedFacts.map((fact) => {
                const isCited = citedFactIds.has(fact.fact_id);
                const formatted = formatContextualFact(fact, matchDetail.teams, players);

                return (
                  <article
                    key={fact.fact_id}
                    className={`rounded-[16px] border p-4 ${
                      isCited
                        ? "border-[#D4CAFA] bg-white shadow-xs"
                        : "border-[#E3E4E0] bg-white/80"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h4 className="font-display text-sm font-bold text-[#20232D]">
                        {formatted.title}
                      </h4>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isCited ? (
                          <ClayChip tone="brand">
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            <span>Used in this explanation</span>
                          </ClayChip>
                        ) : null}
                        <ClayChip
                          tone={fact.evidence_status === "OBSERVED" ? "positive" : "neutral"}
                        >
                          {fact.evidence_status === "OBSERVED" ? "Observed" : "Derived"}
                        </ClayChip>
                      </div>
                    </div>

                    <p className="mt-2 text-sm leading-relaxed text-[#555B66]">
                      {formatted.summary}
                    </p>

                    {formatted.metrics.length > 0 ? (
                      <dl className="mt-2.5 flex flex-wrap gap-2">
                        {formatted.metrics.map((m) => (
                          <div
                            key={`${m.label}-${m.value}`}
                            className="rounded-lg border border-[#E3E4E0] bg-[#F8F8F6] px-2.5 py-1 text-xs tabular-nums"
                          >
                            <dt className="inline text-[#555B66]">{m.label}: </dt>
                            <dd className="inline font-semibold text-[#20232D]">{m.value}</dd>
                          </div>
                        ))}
                      </dl>
                    ) : null}

                    {fact.supporting_event_ids.length > 0 ? (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {fact.supporting_event_ids.map((evId) => {
                          const ev = eventsById.get(evId);
                          if (!ev) {
                            return (
                              <span
                                key={evId}
                                className="inline-flex items-center rounded-full border border-[#E3E4E0] bg-[#EAEBE7] px-2.5 py-1 font-mono text-xs text-[#555B66]"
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
                              onClick={() => onHighlightEvent(active ? null : evId)}
                              className={`inline-flex min-h-8 items-center gap-1.5 rounded-full px-3 py-1 font-mono text-xs font-semibold tabular-nums cursor-pointer ${
                                active
                                  ? "clay-primary text-white"
                                  : "clay-button text-[#4C35B8]"
                              }`}
                            >
                              <Crosshair className="h-3 w-3" aria-hidden="true" />
                              <span>
                                {`${ev.event_type} · ${formatEventTime(
                                  ev.elapsed_seconds,
                                  ev.sequence_index,
                                  state.timingMode
                                )}`}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    ) : null}

                    {fact.limitations.length > 0 ? (
                      <p className="mt-2 text-xs text-[#785319]">
                        Limitation: {fact.limitations.join("; ")}
                      </p>
                    ) : null}

                    <details className="mt-2.5 text-xs text-[#737985]">
                      <summary className="cursor-pointer hover:text-[#20232D]">
                        Technical details
                      </summary>
                      <div className="mt-1 font-mono text-[11px]">
                        Record {fact.fact_id} · Method: {fact.derivation_method} · Status:{" "}
                        {fact.evidence_status}
                      </div>
                    </details>
                  </article>
                );
              })}
            </div>
          )}
        </div>

        {/* Relevant Extra Cited Events */}
        {extraCitedEventIds.length > 0 ? (
          <div className="mt-5 space-y-2">
            <h3 className="font-display text-sm font-bold text-[#20232D]">
              Additional relevant round events ({extraCitedEventIds.length})
            </h3>
            <div className="flex flex-wrap gap-2">
              {extraCitedEventIds.map((evId) => {
                const ev = eventsById.get(evId);
                if (!ev) {
                  return (
                    <span
                      key={evId}
                      className="rounded-full bg-[#EAEBE7] px-3 py-1 font-mono text-xs text-[#555B66]"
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
                    onClick={() => onHighlightEvent(active ? null : evId)}
                    className={`inline-flex min-h-9 items-center gap-1.5 rounded-full px-3 py-1.5 font-mono text-xs font-semibold tabular-nums cursor-pointer ${
                      active ? "clay-primary text-white" : "clay-button text-[#4C35B8]"
                    }`}
                  >
                    <Crosshair className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>
                      {`${ev.event_type} · ${formatEventTime(
                        ev.elapsed_seconds,
                        ev.sequence_index,
                        state.timingMode
                      )}`}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        ) : null}

        {/* Data Limitations */}
        <div className="mt-5 rounded-[16px] border border-[#EED9B8] bg-[#FBF5EA] p-4">
          <div className="flex items-center gap-2 text-xs font-bold text-[#785319]">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Data limitations</span>
          </div>
          {allLimitations.length === 0 ? (
            <p className="mt-1.5 text-xs text-[#555B66]">
              No missing event references were flagged for this round.
            </p>
          ) : (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[#785319]">
              {allLimitations.map((lim) => (
                <li key={lim}>{lim}</li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
