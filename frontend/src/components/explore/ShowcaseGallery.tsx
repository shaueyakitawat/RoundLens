"use client";

import { useState } from "react";
import { ArrowRight, Calendar, Compass, Database, Globe, RefreshCw } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayChip } from "@/components/ui/ClayChip";
import { isQualifyingKeyReviewRound } from "@/hooks/useRoundReview";
import {
  extractClutchVisual,
  extractEconomyUpsetVisual,
  formatCredits,
} from "@/lib/formatting/evidence";
import {
  getShowcasePresentation,
  partitionShowcaseItems,
  type ExploreCategoryKey,
} from "@/lib/formatting/presentation";
import type {
  DemoConfigDto,
  DemoShowcaseItemDto,
  GridDiscoveryResponseDto,
  MatchSummaryDto,
  RoundReviewMapDetailDto,
  RoundReviewRoundDto,
} from "@/types/api";

interface ShowcaseGalleryProps {
  demoConfig: DemoConfigDto | null;
  matches: MatchSummaryDto[];
  onSelectShowcase: (item: DemoShowcaseItemDto) => void;
  roundReviewMapDetail?: RoundReviewMapDetailDto | null;
  onSelectProfessionalRound?: (matchId: string, mapId: string, roundNumber: number) => void;
  gridDiscovery?: GridDiscoveryResponseDto | null;
  gridLoading?: boolean;
  onRefreshGridDiscovery?: () => void;
}

const CATEGORY_FILTERS: Array<{ key: ExploreCategoryKey; label: string }> = [
  { key: "all", label: "All examples" },
  { key: "comebacks", label: "Comebacks & revivals" },
  { key: "clutches", label: "Clutches" },
  { key: "economy", label: "Economy upsets" },
  { key: "limits", label: "Limits & ordinary rounds" },
];

function CategoryChipTone(categoryKey: Exclude<ExploreCategoryKey, "all">) {
  switch (categoryKey) {
    case "comebacks":
      return "brand" as const;
    case "clutches":
      return "positive" as const;
    case "economy":
      return "citadel" as const;
    case "limits":
    default:
      return "warning" as const;
  }
}

const TRIGGER_LABELS: Record<string, string> = {
  CLUTCH: "Clutch",
  ECONOMY_UPSET: "Economy upset",
  ADVANTAGE_REVERSAL: "Advantage reversal",
};

function buildProStatLabel(
  rnd: RoundReviewRoundDto,
  mapDetail: RoundReviewMapDetailDto
): string {
  const cited = new Set(rnd.supporting_fact_ids ?? []);
  const clutch = extractClutchVisual(rnd.contextual_facts, mapDetail.teams, mapDetail.roster, cited);
  const econ = extractEconomyUpsetVisual(rnd.contextual_facts, mapDetail.teams, cited);
  const parts: string[] = [];
  if (clutch) parts.push(`${clutch.defeatedLabel} (${clutch.playerName})`);
  if (econ) parts.push(`${formatCredits(econ.winnerEquipment)} vs ${formatCredits(econ.loserEquipment)}`);
  if (parts.length > 0) return parts.join(" · ");
  return `Score ${rnd.score_after[mapDetail.teams[0]?.team_id ?? ""] ?? 0}–${rnd.score_after[mapDetail.teams[1]?.team_id ?? ""] ?? 0}`;
}

export function ShowcaseGallery({
  demoConfig,
  matches,
  onSelectShowcase,
  roundReviewMapDetail = null,
  onSelectProfessionalRound,
  gridDiscovery = null,
  gridLoading = false,
  onRefreshGridDiscovery,
}: ShowcaseGalleryProps) {
  const [filter, setFilter] = useState<ExploreCategoryKey>("all");

  const proKeyRounds = roundReviewMapDetail
    ? [...roundReviewMapDetail.rounds]
        .filter(isQualifyingKeyReviewRound)
        .filter((rnd) => {
          if (filter === "all") return true;
          const allTrigs = [rnd.primary_trigger, ...rnd.additional_triggers];
          if (filter === "clutches") return allTrigs.includes("CLUTCH");
          if (filter === "economy") return allTrigs.includes("ECONOMY_UPSET");
          return false;
        })
        .sort(
          (a, b) =>
            b.additional_triggers.length - a.additional_triggers.length ||
            a.round_number - b.round_number
        )
    : [];

  const items = demoConfig?.showcase_scenarios ?? [];
  const { exhibitionJumps, standaloneScenarios } = partitionShowcaseItems(
    items,
    demoConfig?.default_match_id
  );

  const matchesFilter = (item: DemoShowcaseItemDto) => {
    if (filter === "all") return true;
    return getShowcasePresentation(item, matches).categoryKey === filter;
  };

  const filteredExhibition = exhibitionJumps.filter(matchesFilter);
  const filteredStandalone = standaloneScenarios.filter(matchesFilter);

  const renderScenarioCard = (item: DemoShowcaseItemDto, isExhibition: boolean) => {
    const info = getShowcasePresentation(item, matches);
    return (
      <article
        key={item.showcase_id}
        className="clay-card flex flex-col justify-between p-5 transition-shadow hover:shadow-[0_10px_24px_-10px_rgba(32,35,45,0.14)]"
      >
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <ClayChip tone={CategoryChipTone(info.categoryKey)}>{info.categoryLabel}</ClayChip>
            <span className="text-xs font-medium text-[#555B66]">{info.contextLabel}</span>
          </div>

          <h3 className="mt-3 font-display text-lg font-bold tracking-tight text-[#20232D]">
            {info.fanTitle}
          </h3>
          <p className="mt-1.5 text-sm leading-relaxed text-[#555B66]">{info.subtitle}</p>
        </div>

        <div className="mt-4 space-y-3 border-t border-[#E3E4E0] pt-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-display text-sm font-bold text-[#20232D] tabular-nums">
              {info.statLabel}
            </span>
            <ClayButton
              variant={isExhibition ? "primary" : "secondary"}
              size="sm"
              onClick={() => onSelectShowcase(item)}
            >
              <span>Watch round</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </ClayButton>
          </div>

          <details className="text-xs text-[#737985]">
            <summary className="cursor-pointer hover:text-[#20232D]">
              Scenario reference
            </summary>
            <p className="mt-1 font-mono text-[11px] leading-relaxed">
              {item.title} ({item.showcase_id})
            </p>
          </details>
        </div>
      </article>
    );
  };

  return (
    <section aria-label="Explore key rounds" className="clay-enter space-y-6">
      {/* Editorial Intro Header */}
      <div className="flex flex-col gap-3 border-b border-[#E3E4E0] pb-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <ClayChip tone="brand">
              <Compass className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Curated &amp; detected key rounds</span>
            </ClayChip>
          </div>
          <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight text-[#20232D] sm:text-3xl">
            Explore key rounds
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-[#555B66]">
            Browse verified moments from official VCT completed-round reviews alongside interactive
            synthetic AI replay demonstrations. Each source mode stays clearly separated.
          </p>
        </div>
      </div>

      {/* Simple Category Filter */}
      <div
        role="group"
        aria-label="Filter rounds by type"
        className="flex flex-wrap items-center gap-2"
      >
        {CATEGORY_FILTERS.map((cat) => {
          const active = filter === cat.key;
          return (
            <button
              key={cat.key}
              type="button"
              aria-pressed={active}
              onClick={() => setFilter(cat.key)}
              className={`min-h-10 rounded-full px-4 py-1.5 text-sm font-semibold transition-all cursor-pointer ${
                active
                  ? "clay-primary text-white"
                  : "border border-[#D9DBD5] bg-white text-[#555B66] hover:text-[#20232D]"
              }`}
            >
              {cat.label}
            </button>
          );
        })}
      </div>

      {/* Professional Match Moments (Derived strictly from VCT Reference API response) */}
      {roundReviewMapDetail && proKeyRounds.length > 0 && onSelectProfessionalRound ? (
        <div className="space-y-3 border-b border-[#E3E4E0] pb-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-display text-lg font-bold text-[#20232D]">
                  Professional match moments
                </h2>
                <ClayChip tone="brand">
                  <Database className="h-3 w-3" aria-hidden="true" />
                  <span>{roundReviewMapDetail.source_label}</span>
                </ClayChip>
              </div>
              <p className="mt-0.5 text-xs text-[#555B66]">
                {roundReviewMapDetail.teams.map((t) => t.name).join(" vs ")} ·{" "}
                {roundReviewMapDetail.tournament_name ?? "VCT"} · {roundReviewMapDetail.map_name} ·
                Deterministic analysis (no external AI)
              </p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {proKeyRounds.map((rnd) => {
              const isCombined = rnd.additional_triggers.length > 0;
              const statLine = buildProStatLabel(rnd, roundReviewMapDetail);
              const teamLabel = roundReviewMapDetail.teams.map((t) => t.name).join(" vs ");
              return (
                <article
                  key={rnd.round_id}
                  className={`clay-card flex flex-col justify-between p-5 transition-shadow hover:shadow-[0_10px_24px_-10px_rgba(32,35,45,0.14)] ${
                    isCombined ? "border-[#C7BDFB] ring-1 ring-[#6850DA]/25 md:col-span-2 lg:col-span-1" : ""
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {rnd.primary_trigger ? (
                          <ClayChip tone={isCombined ? "brand" : "positive"}>
                            {TRIGGER_LABELS[rnd.primary_trigger] ?? rnd.primary_trigger}
                          </ClayChip>
                        ) : null}
                        {rnd.additional_triggers.map((t) => (
                          <ClayChip key={t} tone="citadel">
                            + {TRIGGER_LABELS[t] ?? t}
                          </ClayChip>
                        ))}
                      </div>
                      <span className="text-xs font-medium text-[#555B66]">
                        {roundReviewMapDetail.map_name} · Round {rnd.round_number}
                      </span>
                    </div>

                    <div className="mt-2 text-xs text-[#555B66]">
                      {teamLabel} · {roundReviewMapDetail.tournament_name ?? "VCT"}
                    </div>

                    <h3 className="mt-1.5 font-display text-lg font-bold tracking-tight text-[#20232D]">
                      {rnd.headline ?? `Round ${rnd.round_number}`}
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-[#555B66]">
                      {rnd.explanation}
                    </p>
                  </div>

                  <div className="mt-4 space-y-2 border-t border-[#E3E4E0] pt-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-display text-xs font-bold text-[#20232D] tabular-nums sm:text-sm">
                        {statLine}
                      </span>
                      <ClayButton
                        variant="primary"
                        size="sm"
                        onClick={() =>
                          onSelectProfessionalRound(
                            roundReviewMapDetail.match_id,
                            roundReviewMapDetail.map_id,
                            rnd.round_number
                          )
                        }
                      >
                        <span>Review round</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </ClayButton>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Discover Professional Matches via GRID Open Access (Metadata only where full round logs unavailable) */}
      {gridDiscovery || gridLoading ? (
        <div className="space-y-3 border-b border-[#E3E4E0] pb-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-display text-lg font-bold text-[#20232D]">
                  Discover professional matches
                </h2>
                <ClayChip tone={gridDiscovery?.status === "verified" ? "positive" : "neutral"}>
                  <Globe className="h-3 w-3" aria-hidden="true" />
                  <span>
                    {gridDiscovery?.status === "verified"
                      ? `GRID Open Access · ${gridDiscovery.total_series_reported ?? gridDiscovery.series.length} VALORANT series`
                      : gridLoading
                        ? "Checking GRID Open Access…"
                        : "GRID metadata unavailable"}
                  </span>
                </ClayChip>
              </div>
              <p className="mt-0.5 text-xs text-[#555B66]">
                {gridDiscovery?.attribution ??
                  "Bridging official VCT match metadata discovery with RoundLens completed-round review datasets."}
              </p>
            </div>

            {onRefreshGridDiscovery ? (
              <ClayButton
                variant="secondary"
                size="sm"
                disabled={gridLoading}
                onClick={onRefreshGridDiscovery}
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${gridLoading ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
                <span>Refresh</span>
              </ClayButton>
            ) : null}
          </div>

          {gridDiscovery && gridDiscovery.series.length > 0 ? (
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {gridDiscovery.series.slice(0, 6).map((s) => {
                const teamLabel =
                  s.teams.length > 0
                    ? s.teams.map((t) => t.name).join(" vs ")
                    : `Series ${s.series_id}`;
                const formattedDate = s.scheduled_start
                  ? s.scheduled_start.slice(0, 10)
                  : "Schedule unavailable";
                return (
                  <article
                    key={s.series_id}
                    className="clay-card flex flex-col justify-between gap-3 p-4"
                  >
                    <div>
                      <div className="flex flex-wrap items-center justify-between gap-1.5 text-[11px] text-[#555B66]">
                        <span className="font-mono">GRID #{s.series_id}</span>
                        {s.series_format ? (
                          <ClayChip tone="neutral">{s.series_format}</ClayChip>
                        ) : null}
                      </div>
                      <h3 className="mt-1.5 font-display text-base font-bold text-[#20232D]">
                        {teamLabel}
                      </h3>
                      <p className="mt-0.5 line-clamp-2 text-xs text-[#555B66]">
                        {s.tournament_name}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-[#555B66]">
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="h-3 w-3 text-[#737985]" aria-hidden="true" />
                          <span>{formattedDate}</span>
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>{s.match_status}</span>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2 border-t border-[#E3E4E0] pt-2.5">
                      {s.review_available &&
                      s.review_match_id &&
                      s.review_map_id &&
                      onSelectProfessionalRound ? (
                        <ClayButton
                          variant="primary"
                          size="xs"
                          onClick={() =>
                            onSelectProfessionalRound(s.review_match_id!, s.review_map_id!, 14)
                          }
                        >
                          <span>Review round</span>
                          <ArrowRight className="h-3 w-3" aria-hidden="true" />
                        </ClayButton>
                      ) : (
                        <ClayChip tone="warning">{s.review_status_label}</ClayChip>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="rounded-[14px] border border-[#E3E4E0] bg-[#F8F8F6] px-4 py-3 text-xs text-[#555B66]">
              {gridLoading
                ? "Retrieving bounded VALORANT match metadata from GRID Central Data…"
                : gridDiscovery?.message ||
                  "No GRID Open Access series metadata available right now. Authorized VCT Reference reviews and synthetic replay remain active."}
            </div>
          )}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-display text-lg font-bold text-[#20232D]">
            Synthetic AI showcase demonstrations
          </h2>
          <ClayChip tone="warning">
            {demoConfig?.source_label ?? "SYNTHETIC REPLAY — DEMONSTRATION DATA"}
          </ClayChip>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="clay-card p-8 text-center text-sm text-[#555B66]">
          Loading curated demonstration scenarios…
        </div>
      ) : (
        <div className="space-y-8">
          {/* Group 1: Coherent Exhibition Match */}
          {filteredExhibition.length > 0 ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-display text-lg font-bold text-[#20232D]">
                  Vanguard vs Citadel — Exhibition rounds
                </h2>
                <span className="text-xs text-[#555B66]">
                  10-round exhibition on Haven ({filteredExhibition.length} featured)
                </span>
              </div>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {filteredExhibition.map((item) => renderScenarioCard(item, true))}
              </div>
            </div>
          ) : null}

          {/* Group 2: More Replay Examples */}
          {filteredStandalone.length > 0 ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-display text-lg font-bold text-[#20232D]">
                  More replay examples
                </h2>
                <span className="text-xs text-[#555B66]">
                  Standalone single-round fixtures testing edge cases and silence rules
                </span>
              </div>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {filteredStandalone.map((item) => renderScenarioCard(item, false))}
              </div>
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}
