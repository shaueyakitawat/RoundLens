"use client";

import { useEffect, useRef } from "react";
import { AlertTriangle, CheckCircle2, Crosshair, FileSearch, ShieldCheck, X } from "lucide-react";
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
      className="fixed inset-0 z-50 flex justify-end bg-[#1D1936]/35 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-drawer-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="clay-scroll flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-white/85 bg-gradient-to-b from-[#FFFFFF] via-[#F7F5FF] to-[#EFEBF9] p-5 shadow-[-20px_0_48px_-14px_rgba(36,35,59,0.28)] sm:rounded-l-[30px] sm:p-6">
        {/* Drawer Header */}
        <div className="flex items-start justify-between gap-3 border-b border-[#E4DFF2] pb-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[14px] bg-[#E9E3FC] text-[#7856E8] shadow-[inset_0_2px_3px_rgba(255,255,255,0.9)]">
              <FileSearch className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-bold uppercase tracking-widest text-[#7856E8]">
                  Evidence Audit · Round {state.roundNumber}
                </span>
                <ClayChip tone="neutral" className="text-[10px]">
                  {explanation?.generation_source ?? "ANALYSIS"}
                </ClayChip>
              </div>
              <h2
                id="evidence-drawer-title"
                className="mt-1 font-display text-lg font-extrabold tracking-tight text-[#24233B]"
              >
                Why should I trust this explanation?
              </h2>
              <p className="mt-0.5 text-xs text-[#615D78]">
                Source: {analysis.source_label} · Observed events separated from deterministic
                derivations.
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
            <X className="h-4 w-4 text-[#24233B]" />
          </ClayIconButton>
        </div>

        {/* Supporting Contextual Facts */}
        <div className="mt-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-xs font-extrabold uppercase tracking-wider text-[#615D78]">
              Supporting Contextual Facts ({sortedFacts.length})
            </h3>
            <span className="text-[11px] font-medium text-[#6C6684]">
              Click any cited event to locate
            </span>
          </div>

          {sortedFacts.length === 0 ? (
            <div className="clay-recessed rounded-[18px] p-4 text-xs text-[#615D78]">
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
                    className={`rounded-[20px] border p-4 shadow-[0_10px_20px_-14px_rgba(56,48,96,0.2),inset_0_2px_3px_rgba(255,255,255,0.9)] ${
                      isCited
                        ? "border-[#D7CEFA] bg-gradient-to-br from-[#FFFFFF] to-[#F4F0FF]"
                        : "border-white/90 bg-white/90"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-display text-xs font-extrabold text-[#24233B]">
                        {formatted.title}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isCited ? (
                          <ClayChip tone="brand" className="text-[10px]">
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            <span>Cited</span>
                          </ClayChip>
                        ) : null}
                        <ClayChip
                          tone={fact.evidence_status === "OBSERVED" ? "positive" : "neutral"}
                          className="text-[10px]"
                        >
                          {fact.evidence_status}
                        </ClayChip>
                      </div>
                    </div>

                    <p className="mt-2 text-xs leading-relaxed text-[#4E4A66]">
                      {formatted.summary}
                    </p>

                    {formatted.metrics.length > 0 ? (
                      <dl className="mt-2.5 flex flex-wrap gap-1.5">
                        {formatted.metrics.map((m) => (
                          <div
                            key={`${m.label}-${m.value}`}
                            className="rounded-full bg-[#F2EFFC] px-2.5 py-0.5 text-[11px] tabular-nums"
                          >
                            <dt className="inline text-[#615D78]">{m.label}: </dt>
                            <dd className="inline font-semibold text-[#24233B]">{m.value}</dd>
                          </div>
                        ))}
                      </dl>
                    ) : null}

                    {fact.supporting_event_ids.length > 0 ? (
                      <div className="mt-2.5 flex flex-wrap gap-1.5">
                        {fact.supporting_event_ids.map((evId) => {
                          const ev = eventsById.get(evId);
                          if (!ev) {
                            return (
                              <span
                                key={evId}
                                className="inline-flex items-center rounded-full border border-[#EAE5F5] bg-[#EFEBF8] px-2.5 py-1 font-mono text-[11px] font-medium text-[#6C6684]"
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
                              className={`inline-flex min-h-8 items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-[11px] font-semibold tabular-nums cursor-pointer ${
                                active
                                  ? "clay-primary text-white"
                                  : "clay-button text-[#5335B8]"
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

                    <p className="mt-2 text-[11px] text-[#6C6684]">
                      Method: <span className="font-mono">{fact.derivation_method}</span>
                    </p>

                    {fact.limitations.length > 0 ? (
                      <div className="mt-1 text-[11px] text-[#7A4C0E]">
                        Limitations: {fact.limitations.join("; ")}
                      </div>
                    ) : null}
                  </article>
                );
              })}
            </div>
          )}
        </div>

        {/* Additional Cited Timeline Events not already listed inside a fact card */}
        {extraCitedEventIds.length > 0 ? (
          <div className="mt-5">
            <h3 className="font-display text-xs font-extrabold uppercase tracking-wider text-[#615D78]">
              Additional Cited Timeline Events ({extraCitedEventIds.length})
            </h3>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {extraCitedEventIds.map((evId) => {
                const ev = eventsById.get(evId);
                if (!ev) {
                  return (
                    <span
                      key={evId}
                      className="rounded-full bg-[#EFEBF8] px-3 py-1 font-mono text-xs text-[#6C6684]"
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
                      active ? "clay-primary text-white" : "clay-button text-[#5335B8]"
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

        {/* Limitations & Epistemic Boundaries */}
        <div className="mt-5 rounded-[20px] border border-[#F8D89B]/80 bg-[#FFF8EB] p-4">
          <div className="flex items-center gap-2 font-display text-xs font-extrabold uppercase tracking-wider text-[#7A4C0E]">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            <span>Evidence Boundaries &amp; Limitations</span>
          </div>
          {allLimitations.length === 0 ? (
            <p className="mt-1.5 text-xs text-[#615D78]">
              All cited facts verified against round telemetry without missing references.
            </p>
          ) : (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[#7A4C0E]">
              {allLimitations.map((lim) => (
                <li key={lim}>{lim}</li>
              ))}
            </ul>
          )}
        </div>

        {/* Metadata Provenance Strip */}
        {explanation ? (
          <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-[#E4DFF2] pt-4 text-[11px] text-[#6C6684]">
            <ShieldCheck className="h-3.5 w-3.5 text-[#258267]" aria-hidden="true" />
            <span className="font-mono">
              schema v{explanation.schema_version} · rules v{explanation.rule_version} ·{" "}
              {explanation.cache_hit ? "cache hit" : "fresh record"}
            </span>
          </div>
        ) : null}
      </div>
    </div>
  );
}
