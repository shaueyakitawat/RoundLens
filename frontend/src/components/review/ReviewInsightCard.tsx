"use client";

import { AlertTriangle, Award, Coins, FileSearch, HelpCircle } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayChip } from "@/components/ui/ClayChip";
import { ClayProgress } from "@/components/ui/ClayProgress";
import {
  extractClutchVisual,
  extractEconomyUpsetVisual,
  formatCredits,
} from "@/lib/formatting/evidence";
import { getTeamPalette } from "@/lib/formatting/presentation";
import type { RoundReviewMapDetailDto, RoundReviewRoundDto } from "@/types/api";

interface ReviewInsightCardProps {
  mapDetail: RoundReviewMapDetailDto;
  round: RoundReviewRoundDto;
  onOpenEvidence: () => void;
}

const TRIGGER_LABELS: Record<string, string> = {
  ADVANTAGE_REVERSAL: "Advantage reversal",
  CLUTCH: "Clutch",
  ECONOMY_UPSET: "Economy upset",
};

const QUALITY_LABELS: Record<string, string> = {
  MEANINGFUL_INSIGHT: "Meaningful insight",
  LIMITED_EVIDENCE: "Limited evidence",
  OUTCOME_ONLY: "Outcome only",
  INSUFFICIENT_DATA: "Insufficient data",
};

const DELIVERY_LABELS: Record<string, string> = {
  READY: "Ready",
  SILENT_NORMAL_ROUND: "Silent",
  ABSTAINED: "Abstained",
  BLOCKED_BY_PERMISSION: "Blocked by permission",
  UNAVAILABLE: "Unavailable",
};

function formatClutchCategoryLabel(raw?: string | null): string {
  switch (raw) {
    case "OBJECTIVE_BASED":
      return "Source-reported clutch (objective outcome round)";
    case "CONVENTIONAL_ELIMINATION":
      return "Source-reported clutch (elimination round)";
    default:
      return "Source-reported round clutch notable";
  }
}

export function ReviewInsightCard({
  mapDetail,
  round,
  onOpenEvidence,
}: ReviewInsightCardProps) {
  const teamA = mapDetail.teams[0];
  const teamB = mapDetail.teams[1] ?? mapDetail.teams[0];
  const paletteA = getTeamPalette(teamA, 0);
  const paletteB = getTeamPalette(teamB, 1);

  const equipByTeam = new Map(round.team_equipment.map((eq) => [eq.team_id, eq]));
  const eqA = teamA ? equipByTeam.get(teamA.team_id) : undefined;
  const eqB = teamB ? equipByTeam.get(teamB.team_id) : undefined;
  const valA = eqA?.equipment_value ?? null;
  const valB = eqB?.equipment_value ?? null;
  const bankA = teamA ? (round.source_bank_totals[teamA.team_id] ?? null) : null;
  const bankB = teamB ? (round.source_bank_totals[teamB.team_id] ?? null) : null;

  const isQualifying =
    round.round_classification === "UPSET" &&
    round.primary_trigger !== null &&
    round.primary_trigger !== undefined &&
    round.delivery_status === "READY" &&
    Boolean(round.headline) &&
    Boolean(round.explanation);

  if (!isQualifying) {
    const maxVal = Math.max(1, valA ?? 0, valB ?? 0);
    return (
      <section
        aria-label="Completed-round review finding"
        className="clay-card clay-enter border-[#DDDFDA] bg-[#F8F8F6] p-5"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <ClayChip tone="neutral">
                <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Round {round.round_number} · Indeterminate scope</span>
              </ClayChip>
              <ClayChip tone="neutral">Deterministic analysis</ClayChip>
            </div>
            <h2 className="mt-2.5 font-display text-lg font-bold text-[#20232D]">
              No qualifying clutch or economy upset was identified in the available records.
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-[#555B66]">
              Intra-round advantage reversals cannot be assessed with this dataset.
            </p>
          </div>

          <ClayButton variant="secondary" size="sm" onClick={onOpenEvidence}>
            <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
            <span>View evidence</span>
          </ClayButton>
        </div>

        {/* Recorded Economy & Remaining Bank Summary */}
        <div className="mt-4 grid gap-3 rounded-[14px] border border-[#E3E4E0] bg-white p-3.5 sm:grid-cols-2">
          {[
            { team: teamA, val: valA, bank: bankA, palette: paletteA, eq: eqA },
            { team: teamB, val: valB, bank: bankB, palette: paletteB, eq: eqB },
          ].map(({ team, val, bank, palette, eq }) => {
            if (!team) return null;
            const pct = val === null ? 0 : Math.min(100, (val / maxVal) * 100);
            return (
              <div key={team.team_id} className="space-y-1.5">
                <div className="flex items-baseline justify-between gap-2 text-xs">
                  <span className="font-semibold text-[#20232D]">{team.name}</span>
                  <span className="font-mono font-semibold text-[#20232D] tabular-nums">
                    {val === null ? "Loadout unknown" : `Loadout ${formatCredits(val)}`}
                  </span>
                </div>
                <ClayProgress
                  value={pct}
                  max={100}
                  barColorClass={val === null ? "bg-[#D9DBD5]" : palette.barClass}
                  trackClassName="bg-[#EAEBE7]"
                  label={`${team.name} round-start loadout value`}
                />
                <div className="flex items-center justify-between text-[11px] text-[#555B66]">
                  <span>
                    Remaining bank: {bank === null ? "Unknown" : formatCredits(bank)}
                  </span>
                  <span>
                    {eq?.valuation_method === "SOURCE_LOADOUT_VALUE"
                      ? "Source loadout value"
                      : "Loadout unavailable"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    );
  }

  const facts = round.contextual_facts ?? [];
  const citedFactIds = new Set(round.supporting_fact_ids ?? []);
  const clutchVisual = extractClutchVisual(facts, mapDetail.teams, mapDetail.roster, citedFactIds);
  const economyVisual = extractEconomyUpsetVisual(facts, mapDetail.teams, citedFactIds);
  const maxEq = Math.max(
    1,
    valA ?? 0,
    valB ?? 0,
    economyVisual?.winnerEquipment ?? 0,
    economyVisual?.loserEquipment ?? 0
  );

  const showClutchCard = Boolean(clutchVisual);
  const showEconomyCard = Boolean(
    economyVisual || valA !== null || valB !== null
  );

  return (
    <section
      aria-label="Completed-round professional contextual insight"
      aria-live="polite"
      className="clay-insight clay-enter min-w-0 p-4 sm:p-5"
    >
      {/* Editorial Eyebrow + Deterministic Generation Disclosure */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#B6A7FF]">
            Completed-round review
          </span>
          {round.primary_trigger ? (
            <ClayChip tone="darkNeutral">
              {TRIGGER_LABELS[round.primary_trigger] ?? round.primary_trigger}
            </ClayChip>
          ) : null}
          {round.additional_triggers.map((trig) => (
            <ClayChip key={trig} tone="darkNeutral">
              + {TRIGGER_LABELS[trig] ?? trig}
            </ClayChip>
          ))}
          <ClayChip tone="darkNeutral">Deterministic analysis</ClayChip>
          <ClayChip tone="darkNeutral">
            {QUALITY_LABELS[round.insight_quality] ?? round.insight_quality}
          </ClayChip>
          <ClayChip tone="darkNeutral">
            {DELIVERY_LABELS[round.delivery_status] ?? round.delivery_status}
          </ClayChip>
        </div>

        <span className="text-xs text-[#A3A8B5]">Round {round.round_number}</span>
      </div>

      {/* Headline & Grounded Deterministic Explanation */}
      <h2 className="mt-2.5 font-display text-[22px] font-bold leading-snug tracking-tight text-white sm:text-[26px]">
        {round.headline}
      </h2>

      <div className="mt-2 space-y-1">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-[#B6A7FF]">
          Why this outcome stood out · Deterministic analysis
        </div>
        <p className="max-w-3xl text-sm leading-relaxed text-[#D0D4DF] sm:text-[15px]">
          {round.explanation}
        </p>
      </div>

      {/* Evidence Visualizations (Clutch Spotlight + Source-Reported Loadout Economy) */}
      <div className="mt-4 grid min-w-0 gap-3 sm:grid-cols-2">
        {showClutchCard && clutchVisual ? (
          <div
            className={`min-w-0 rounded-[16px] border border-white/10 bg-[#2D313F] p-4 ${
              !showEconomyCard ? "sm:col-span-2" : ""
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-1.5 text-xs font-medium text-[#C2C7D4]">
                  <Award className="h-3.5 w-3.5 text-[#9EEAD0]" aria-hidden="true" />
                  <span>Recorded clutch notable</span>
                </div>
                <div className="mt-1.5 font-display text-lg font-bold text-white">
                  {clutchVisual.playerName}
                  {clutchVisual.teamName ? ` · ${clutchVisual.teamName}` : ""}
                </div>
                <p className="mt-0.5 text-xs text-[#C2C7D4]">
                  {formatClutchCategoryLabel(clutchVisual.clutchCategory)}
                </p>
              </div>
              <div className="font-display text-[36px] font-extrabold leading-none text-[#9EEAD0] tabular-nums">
                {clutchVisual.defeatedLabel}
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#C2C7D4]">
              <ClayChip tone="darkNeutral">
                Round outcome: {(round.ending_reason ?? "Unknown").replaceAll("_", " ")}
              </ClayChip>
              <span className="text-[11px] text-[#A3A8B5]">
                Elimination order and exact timing unavailable in aggregate records.
              </span>
            </div>
          </div>
        ) : null}

        {showEconomyCard ? (
          <div
            className={`min-w-0 rounded-[16px] border border-white/10 bg-[#2D313F] p-4 ${
              !showClutchCard ? "sm:col-span-2" : ""
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex min-w-0 items-start gap-1.5 text-xs font-medium text-[#C2C7D4]">
                <Coins className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EED9B8]" aria-hidden="true" />
                <span className="break-words">Recorded team loadout (SOURCE_LOADOUT_VALUE)</span>
              </div>
              {economyVisual ? (
                <ClayChip tone="darkNeutral">
                  {economyVisual.ratioValue.toFixed(2)}x ratio ·{" "}
                  {formatCredits(Math.abs(economyVisual.disparityValue))} gap
                </ClayChip>
              ) : null}
            </div>

            <div className="mt-3 space-y-2.5">
              {[
                { team: teamA, val: valA, bank: bankA, palette: paletteA },
                { team: teamB, val: valB, bank: bankB, palette: paletteB },
              ].map(({ team, val, bank, palette }) => {
                if (!team) return null;
                const pct = val === null ? 0 : Math.min(100, (val / maxEq) * 100);
                return (
                  <div key={team.team_id}>
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 text-xs">
                      <span className="font-semibold text-white">{team.name}</span>
                      <span className="font-mono text-[#D0D4DF] tabular-nums">
                        {val === null ? "Unknown" : formatCredits(val)}
                        {bank !== null ? ` · Bank ${formatCredits(bank)}` : ""}
                      </span>
                    </div>
                    <ClayProgress
                      value={pct}
                      max={100}
                      barColorClass={val === null ? "bg-white/20" : palette.barClass}
                      trackClassName="bg-[#1B1E28]"
                      label={`${team.name} round-start loadout value`}
                    />
                  </div>
                );
              })}
            </div>
          </div>
        ) : null}
      </div>

      {/* Uncertainty Notice + Supporting Facts + Evidence Drawer Action */}
      <div className="mt-4 flex flex-col items-start justify-between gap-3 border-t border-white/10 pt-3 sm:flex-row sm:items-center">
        <div className="min-w-0 w-full space-y-1 sm:w-auto sm:flex-1">
          {round.uncertainty_notice ? (
            <div className="flex items-start gap-2 text-xs text-[#EED9B8]">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{round.uncertainty_notice}</span>
            </div>
          ) : null}
          {round.supporting_fact_ids.length > 0 ? (
            <div className="break-all font-mono text-[11px] text-[#A3A8B5]">
              Supporting facts: {round.supporting_fact_ids.join(", ")}
            </div>
          ) : null}
        </div>

        <ClayButton variant="primary" size="md" onClick={onOpenEvidence}>
          <FileSearch className="h-4 w-4" aria-hidden="true" />
          <span>View evidence</span>
        </ClayButton>
      </div>
    </section>
  );
}
