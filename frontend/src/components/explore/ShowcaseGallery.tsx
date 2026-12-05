"use client";

import { useState } from "react";
import { ArrowRight, Compass } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayChip } from "@/components/ui/ClayChip";
import {
  getShowcasePresentation,
  partitionShowcaseItems,
  type ExploreCategoryKey,
} from "@/lib/formatting/presentation";
import type { DemoConfigDto, DemoShowcaseItemDto, MatchSummaryDto } from "@/types/api";

interface ShowcaseGalleryProps {
  demoConfig: DemoConfigDto | null;
  matches: MatchSummaryDto[];
  onSelectShowcase: (item: DemoShowcaseItemDto) => void;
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

export function ShowcaseGallery({
  demoConfig,
  matches,
  onSelectShowcase,
}: ShowcaseGalleryProps) {
  const [filter, setFilter] = useState<ExploreCategoryKey>("all");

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
              <span>Curated completed-round demonstrations</span>
            </ClayChip>
            <ClayChip tone="warning">
              {demoConfig?.source_label ?? "SYNTHETIC REPLAY — DEMONSTRATION DATA"}
            </ClayChip>
          </div>
          <h1 className="mt-3 font-display text-2xl font-extrabold tracking-tight text-[#20232D] sm:text-3xl">
            Explore key rounds
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-[#555B66]">
            Jump directly into completed-round reviews covering comebacks, clutches, economy upsets,
            quiet baseline rounds, and cases where limited telemetry prevents a confident explanation.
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
