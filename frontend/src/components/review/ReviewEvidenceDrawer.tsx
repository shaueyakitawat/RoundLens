"use client";

import { useEffect, useRef } from "react";
import { AlertTriangle, FileSearch, ShieldCheck, X } from "lucide-react";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayIconButton } from "@/components/ui/ClayIconButton";
import { formatContextualFact, formatCredits } from "@/lib/formatting/evidence";
import type { RoundReviewMapDetailDto, RoundReviewRoundDto } from "@/types/api";

interface ReviewEvidenceDrawerProps {
  isOpen: boolean;
  mapDetail: RoundReviewMapDetailDto;
  round: RoundReviewRoundDto;
  onClose: () => void;
}

export function ReviewEvidenceDrawer({
  isOpen,
  mapDetail,
  round,
  onClose,
}: ReviewEvidenceDrawerProps) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;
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
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const citedFactIds = new Set(round.supporting_fact_ids ?? []);
  const sortedFacts = [...round.contextual_facts].sort((a, b) => {
    const aCited = citedFactIds.has(a.fact_id) ? 0 : 1;
    const bCited = citedFactIds.has(b.fact_id) ? 0 : 1;
    return aCited - bCited;
  });

  const winnerTeam = mapDetail.teams.find((t) => t.team_id === round.winner_team_id);
  const allLimitations = Array.from(
    new Set([
      ...(round.limitations ?? []),
      ...(round.uncertainty_notice ? [round.uncertainty_notice] : []),
    ])
  );

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#20232D]/45 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="review-evidence-drawer-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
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
                Completed-round aggregate evidence · Round {round.round_number}
              </span>
              <h2
                id="review-evidence-drawer-title"
                className="mt-0.5 font-display text-lg font-extrabold tracking-tight text-[#20232D]"
              >
                Verified round evidence record
              </h2>
              <p className="mt-1 text-xs text-[#555B66]">
                Source provides completed-round aggregate records rather than a chronological kill
                timeline.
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

        {/* Generation & Round Summary Context */}
        <div className="mt-4 space-y-2 rounded-[14px] border border-[#E3E4E0] bg-white p-3.5 text-sm">
          {round.headline ? (
            <div className="font-display font-bold text-[#20232D]">{round.headline}</div>
          ) : (
            <div className="font-display font-bold text-[#20232D]">
              Round {round.round_number} · {winnerTeam ? `${winnerTeam.name} won` : "Outcome recorded"}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#555B66]">
            <span>Source: {mapDetail.source_label}</span>
            <span aria-hidden="true">·</span>
            <span>Deterministic analysis (external AI disabled)</span>
          </div>
          <div className="text-xs text-[#555B66]">
            Recorded outcome: {round.ending_reason ?? "Unknown"} · Classification:{" "}
            {round.round_classification}
          </div>
        </div>

        {/* Recorded Team Loadout & Bank Breakdown */}
        <div className="mt-4 rounded-[14px] border border-[#E3E4E0] bg-white p-3.5">
          <h3 className="font-display text-xs font-bold uppercase tracking-wider text-[#555B66]">
            Round-level economy records
          </h3>
          <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
            {mapDetail.teams.map((team) => {
              const eq = round.team_equipment.find((e) => e.team_id === team.team_id);
              const bank = round.source_bank_totals[team.team_id];
              return (
                <div
                  key={team.team_id}
                  className="rounded-[10px] border border-[#EFEFED] bg-[#F8F8F6] px-3 py-2 text-xs"
                >
                  <div className="font-semibold text-[#20232D]">{team.name}</div>
                  <div className="mt-1 text-[#555B66] tabular-nums">
                    Loadout:{" "}
                    {eq?.equipment_value !== null && eq?.equipment_value !== undefined
                      ? formatCredits(eq.equipment_value)
                      : "Unknown"}
                  </div>
                  <div className="text-[#555B66] tabular-nums">
                    Remaining bank:{" "}
                    {bank !== undefined && bank !== null ? formatCredits(bank) : "Unknown"}
                  </div>
                  <div className="text-[11px] text-[#737985]">
                    Method: {eq?.valuation_method ?? "Unavailable"}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Derived & Observed Structured Facts */}
        <div className="mt-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-bold text-[#20232D]">
              Supporting records ({sortedFacts.length})
            </h3>
            <span className="text-xs text-[#555B66]">No intra-round event links</span>
          </div>

          {sortedFacts.length === 0 ? (
            <div className="rounded-[14px] border border-[#E3E4E0] bg-white p-4 text-sm text-[#555B66]">
              No qualifying clutch or economy upset facts were extracted for this round.
            </div>
          ) : (
            sortedFacts.map((fact) => {
              const isCited = citedFactIds.has(fact.fact_id);
              const formatted = formatContextualFact(fact, mapDetail.teams, mapDetail.roster);
              return (
                <article
                  key={fact.fact_id}
                  className="rounded-[14px] border border-[#E3E4E0] bg-white p-4 shadow-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-display text-sm font-bold text-[#20232D]">
                      {formatted.title}
                    </span>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <ClayChip tone="neutral">{fact.evidence_status}</ClayChip>
                      {isCited ? (
                        <ClayChip tone="brand">
                          <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                          <span>Cited</span>
                        </ClayChip>
                      ) : null}
                    </div>
                  </div>

                  <p className="mt-1.5 text-sm leading-relaxed text-[#20232D]">
                    {formatted.summary}
                  </p>

                  {formatted.metrics.length > 0 ? (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {formatted.metrics.map((m) => (
                        <span
                          key={`${fact.fact_id}-${m.label}`}
                          className="rounded-md bg-[#F3F3F0] px-2 py-0.5 text-xs text-[#555B66]"
                        >
                          {m.label}: <strong className="text-[#20232D]">{m.value}</strong>
                        </span>
                      ))}
                    </div>
                  ) : null}

                  <div className="mt-2.5 font-mono text-[11px] text-[#737985]">
                    {fact.fact_id} · Method: {fact.derivation_method}
                  </div>
                </article>
              );
            })
          )}
        </div>

        {/* Limitations & Attribution */}
        <div className="mt-5 space-y-3 border-t border-[#E3E4E0] pt-4 text-xs text-[#555B66]">
          {allLimitations.length > 0 ? (
            <div className="rounded-[14px] border border-[#EED9B8] bg-[#FBF5EA] p-3.5 text-[#785319]">
              <div className="mb-1.5 flex items-center gap-1.5 font-semibold">
                <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Known dataset limitations</span>
              </div>
              <ul className="list-disc space-y-1 pl-4">
                {allLimitations.map((lim) => (
                  <li key={lim}>{lim}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <p className="leading-relaxed">{mapDetail.source_attribution}</p>
        </div>
      </div>
    </div>
  );
}
