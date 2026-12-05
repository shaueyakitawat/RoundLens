"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  Database,
  Layers,
  Loader2,
  PlayCircle,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { TransparencyPanel } from "@/components/evaluation/TransparencyPanel";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";
import { ShowcaseGallery } from "@/components/explore/ShowcaseGallery";
import { InsightCard } from "@/components/insights/InsightCard";
import { SpectatorHeader } from "@/components/layout/SpectatorHeader";
import { ObjectiveAndFeed } from "@/components/replay/ObjectiveAndFeed";
import { ReplayTransport } from "@/components/replay/ReplayTransport";
import { ScoreboardBar } from "@/components/replay/ScoreboardBar";
import { TeamPanels } from "@/components/replay/TeamPanels";
import { ProfessionalMatchReview } from "@/components/review/ProfessionalMatchReview";
import { IntroBanner } from "@/components/spectator/IntroBanner";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayChip } from "@/components/ui/ClayChip";
import { useReplaySession } from "@/hooks/useReplaySession";
import { useRoundReview } from "@/hooks/useRoundReview";
import type { AppDestination } from "@/lib/formatting/presentation";
import { roundLensApi } from "@/lib/api/client";
import type {
  DemoShowcaseItemDto,
  GridDiscoveryResponseDto,
  IntegrationStatusResponseDto,
} from "@/types/api";

export type WatchMode = "professional" | "replay";

function parseHashDestination(): AppDestination {
  if (typeof window === "undefined") return "watch";
  const hash = window.location.hash.replace(/^#/, "").toLowerCase();
  if (hash === "explore") return "explore";
  if (hash === "how-it-works") return "how-it-works";
  return "watch";
}

export function SpectatorWorkspace() {
  const {
    demoConfig,
    matches,
    matchDetail,
    navigation,
    evaluation,
    evaluationError,
    isBackendWaking,
    state,
    startReplay,
    pause,
    resume,
    setSpeed,
    seekToCursor,
    restartRound,
    restartReplay,
    previousRound,
    nextRound,
    selectRound,
    selectMatch,
    jumpToShowcase,
    retryCurrent,
    retryExplanation,
    regenerateExplanation,
    retryEvaluation,
    setEvidenceOpen,
    highlightEvent,
    freshGeneration,
  } = useReplaySession();

  const roundReview = useRoundReview();
  const [destination, setDestination] = useState<AppDestination>("watch");
  const [watchMode, setWatchMode] = useState<WatchMode>("professional");
  const [introDismissed, setIntroDismissed] = useState(false);
  const [gridDiscovery, setGridDiscovery] = useState<GridDiscoveryResponseDto | null>(null);
  const [gridLoading, setGridLoading] = useState(false);
  const gridAbortRef = useRef<AbortController | null>(null);
  const [integrationStatus, setIntegrationStatus] = useState<IntegrationStatusResponseDto | null>(null);
  const integrationAbortRef = useRef<AbortController | null>(null);

  const loadIntegrationStatus = useCallback(() => {
    if (integrationAbortRef.current) {
      integrationAbortRef.current.abort();
    }
    const controller = new AbortController();
    integrationAbortRef.current = controller;
    void roundLensApi
      .getIntegrationStatus(controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) {
          setIntegrationStatus(res);
        }
      })
      .catch(() => {
        // Optional diagnostic status; evaluation error banner handles degraded backend state
      });
  }, []);

  useEffect(() => {
    if (destination === "how-it-works") {
      const t = setTimeout(() => {
        loadIntegrationStatus();
      }, 0);
      return () => clearTimeout(t);
    }
  }, [destination, loadIntegrationStatus]);

  const loadGridDiscovery = useCallback((refresh = false) => {
    if (gridAbortRef.current) {
      gridAbortRef.current.abort();
    }
    const controller = new AbortController();
    gridAbortRef.current = controller;
    setGridLoading(true);
    void roundLensApi
      .getGridDiscoveredMatches(refresh, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        setGridDiscovery(res);
        setGridLoading(false);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setGridLoading(false);
      });
  }, []);

  useEffect(() => {
    if (destination === "explore" && gridDiscovery === null && !gridLoading) {
      const t = setTimeout(() => {
        loadGridDiscovery(false);
      }, 0);
      return () => clearTimeout(t);
    }
  }, [destination, gridDiscovery, gridLoading, loadGridDiscovery]);

  const pauseReplayIfActive = useCallback(() => {
    if (
      !state.isPaused &&
      (state.lifecycle === "ROUND_ACTIVE" || state.lifecycle === "BUY_PHASE")
    ) {
      pause();
    }
  }, [pause, state.isPaused, state.lifecycle]);

  const handleSelectWatchMode = useCallback(
    (nextMode: WatchMode) => {
      if (watchMode === "replay" && nextMode !== "replay") {
        pauseReplayIfActive();
      }
      setWatchMode(nextMode);
    },
    [pauseReplayIfActive, watchMode]
  );

  // Sync destination on initial mount & browser back/forward hash changes
  useEffect(() => {
    const initial = parseHashDestination();
    if (initial !== "watch") {
      queueMicrotask(() => setDestination(initial));
    }
    const onHashChange = () => {
      const nextDest = parseHashDestination();
      setDestination((prev) => {
        if (prev === "watch" && nextDest !== "watch") {
          pause();
        }
        return nextDest;
      });
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, [pause]);

  const handleNavigate = useCallback(
    (nextDest: AppDestination) => {
      if (destination === "watch" && nextDest !== "watch") {
        // Pause active playback/buy-phase timer cleanly when leaving Watch; never auto-resume
        pauseReplayIfActive();
      }
      setDestination(nextDest);
      if (typeof window !== "undefined") {
        window.history.replaceState(null, "", `#${nextDest}`);
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    },
    [destination, pauseReplayIfActive]
  );

  const handleSelectShowcase = useCallback(
    (item: DemoShowcaseItemDto) => {
      setIntroDismissed(true);
      setWatchMode("replay");
      jumpToShowcase(item);
      setDestination("watch");
      if (typeof window !== "undefined") {
        window.history.replaceState(null, "", "#watch");
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    },
    [jumpToShowcase]
  );

  const handleSelectProfessionalRound = useCallback(
    (matchId: string, mapId: string, roundNumber: number) => {
      pauseReplayIfActive();
      setWatchMode("professional");
      if (
        roundReview.selectedMatchId === matchId &&
        roundReview.selectedMapId === mapId &&
        roundReview.mapDetail
      ) {
        roundReview.selectRound(roundNumber);
      } else {
        roundReview.selectMatch(matchId, mapId, roundNumber);
      }
      setDestination("watch");
      if (typeof window !== "undefined") {
        window.history.replaceState(null, "", "#watch");
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    },
    [pauseReplayIfActive, roundReview]
  );

  // Keyboard shortcuts strictly scoped to Synthetic Replay inside Watch
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (destination !== "watch" || watchMode !== "replay" || state.isEvidenceOpen) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (
        tag === "input" ||
        tag === "select" ||
        tag === "textarea" ||
        tag === "button" ||
        tag === "summary" ||
        tag === "a" ||
        target?.isContentEditable ||
        (typeof target?.closest === "function" && Boolean(target.closest('[role="dialog"]')))
      ) {
        return;
      }

      const canStepTimeline =
        state.isPaused ||
        state.lifecycle === "READY" ||
        state.lifecycle === "ROUND_COMPLETE" ||
        state.lifecycle === "BUY_PHASE" ||
        state.lifecycle === "MATCH_COMPLETE";

      if (e.code === "Space") {
        e.preventDefault();
        if (state.lifecycle === "READY" || state.lifecycle === "MATCH_COMPLETE") {
          startReplay();
        } else if (state.lifecycle === "ROUND_ACTIVE" || state.lifecycle === "BUY_PHASE") {
          if (state.isPaused) {
            resume();
          } else {
            pause();
          }
        }
      } else if (e.code === "ArrowRight" && canStepTimeline) {
        if (state.displayedCursor < state.totalCompetitiveEvents) {
          e.preventDefault();
          void seekToCursor(state.displayedCursor + 1);
        }
      } else if (e.code === "ArrowLeft" && canStepTimeline) {
        if (state.displayedCursor > 0) {
          e.preventDefault();
          void seekToCursor(state.displayedCursor - 1);
        }
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    destination,
    pause,
    resume,
    seekToCursor,
    startReplay,
    state.displayedCursor,
    state.isEvidenceOpen,
    state.isPaused,
    state.lifecycle,
    state.totalCompetitiveEvents,
    watchMode,
  ]);

  const playerTeamById = useMemo(() => {
    const map: Record<string, string> = {};
    for (const p of state.roundStart?.players ?? matchDetail?.roster ?? []) {
      map[p.player_id] = p.team_id;
    }
    return map;
  }, [matchDetail?.roster, state.roundStart?.players]);

  const sourceLabel =
    matchDetail?.source_label ??
    demoConfig?.source_label ??
    "SYNTHETIC REPLAY — DEMONSTRATION DATA";

  const handleExperienceAiReplay = useCallback(() => {
    const scenarios = demoConfig?.showcase_scenarios ?? [];
    const reversalScenario =
      scenarios.find(
        (s) =>
          s.showcase_id.toUpperCase().includes("REVERSAL") ||
          s.title.toLowerCase().includes("comeback") ||
          s.title.toLowerCase().includes("5v3")
      ) ?? scenarios[0];

    setIntroDismissed(true);
    setWatchMode("replay");
    if (reversalScenario) {
      jumpToShowcase(reversalScenario);
    }
    setDestination("watch");
  }, [demoConfig?.showcase_scenarios, jumpToShowcase]);

  const activeFeaturedLabel =
    watchMode === "professional" && roundReview.mapDetail
      ? `${roundReview.mapDetail.teams.map((t) => t.name).join(" vs ")} · ${roundReview.mapDetail.map_name} Round ${roundReview.selectedRoundNumber}`
      : null;

  return (
    <div className="min-h-screen bg-[#F3F3F0] pb-12">
      <SpectatorHeader activeDestination={destination} onNavigate={handleNavigate} />

      <main className="mx-auto mt-3.5 max-w-[1320px] space-y-3.5 px-4 sm:mt-4 sm:space-y-4 sm:px-6 lg:px-8">
        {destination === "explore" ? (
          <ShowcaseGallery
            demoConfig={demoConfig}
            matches={matches}
            onSelectShowcase={handleSelectShowcase}
            roundReviewMapDetail={roundReview.mapDetail}
            onSelectProfessionalRound={handleSelectProfessionalRound}
            gridDiscovery={gridDiscovery}
            gridLoading={gridLoading}
            onRefreshGridDiscovery={() => loadGridDiscovery(true)}
          />
        ) : destination === "how-it-works" ? (
          <TransparencyPanel
            demoConfig={demoConfig}
            evaluation={evaluation}
            evaluationError={evaluationError}
            onRefresh={() => {
              retryEvaluation();
              loadIntegrationStatus();
            }}
            roundReviewMatches={roundReview.matches}
            integrationStatus={integrationStatus}
          />
        ) : (
          /* WATCH WORKSPACE: Mode Toggle -> Active Mode Workspace -> Footer */
          <>
            {/* Optional evaluation service failure alert if metrics endpoint fails */}
            {evaluationError ? (
              <StatusBanner error={evaluationError} onRetry={retryEvaluation} compact />
            ) : null}

            {/* Watch Mode Switcher: Clearly Distinguishes Professional Completed-Round Review vs Synthetic Interactive Replay */}
            <div className="flex flex-col gap-2.5 border-b border-[#E3E4E0] pb-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div
                role="group"
                aria-label="Spectator watch mode"
                className="inline-flex w-fit flex-wrap items-center gap-1.5 rounded-full border border-[#D9DBD5] bg-white p-1 shadow-xs"
              >
                <button
                  type="button"
                  aria-pressed={watchMode === "professional"}
                  onClick={() => handleSelectWatchMode("professional")}
                  className={`inline-flex min-h-9 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all cursor-pointer ${
                    watchMode === "professional"
                      ? "clay-primary text-white"
                      : "text-[#555B66] hover:text-[#20232D]"
                  }`}
                >
                  <Database className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Professional reviews</span>
                </button>
                <button
                  type="button"
                  aria-pressed={watchMode === "replay"}
                  onClick={() => handleSelectWatchMode("replay")}
                  className={`inline-flex min-h-9 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all cursor-pointer ${
                    watchMode === "replay"
                      ? "clay-primary text-white"
                      : "text-[#555B66] hover:text-[#20232D]"
                  }`}
                >
                  <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Interactive replay</span>
                </button>
              </div>

              <p className="text-xs text-[#555B66]">
                {watchMode === "professional"
                  ? "Real VCT completed rounds · Deterministic clutch & economy insights (no AI replay)"
                  : "Synthetic ordered telemetry · Chronological playback & AI-planned explanations"}
              </p>
            </div>

            {!introDismissed ? (
              <IntroBanner
                mode={watchMode}
                featuredLabel={activeFeaturedLabel}
                onStartReplay={() => {
                  setIntroDismissed(true);
                  startReplay();
                }}
                onExperienceAiReplay={
                  demoConfig ? handleExperienceAiReplay : () => handleSelectWatchMode("replay")
                }
                onExploreRounds={() => handleNavigate("explore")}
                onDismiss={() => setIntroDismissed(true)}
              />
            ) : null}

            {watchMode === "professional" ? (
              <ProfessionalMatchReview
                review={roundReview}
                onSwitchToReplay={() => handleSelectWatchMode("replay")}
              />
            ) : (
              <>
                {/* A. Synthetic Match Context Bar */}
                <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
              <div className="flex flex-wrap items-center gap-2.5">
                {matches.length > 0 ? (
                  <label className="relative flex min-w-0 items-center gap-2">
                    <span className="shrink-0 text-xs font-semibold text-[#555B66]">
                      Select replay
                    </span>
                    <div className="relative flex min-w-0 items-center">
                      <Layers
                        aria-hidden="true"
                        className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-[#6850DA]"
                      />
                      <select
                        aria-label="Select replay"
                        value={state.matchId ?? ""}
                        onChange={(e) => selectMatch(e.target.value)}
                        className="min-h-9 w-full appearance-none rounded-full border border-[#D9DBD5] bg-white pl-8 pr-8 text-xs font-semibold text-[#20232D] shadow-xs hover:border-[#B9BCC4] sm:w-auto sm:max-w-[360px]"
                      >
                        {matches.map((m) => (
                          <option key={m.match_id} value={m.match_id}>
                            {m.display_name}
                          </option>
                        ))}
                      </select>
                      <ChevronDown
                        aria-hidden="true"
                        className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-[#555B66]"
                      />
                    </div>
                  </label>
                ) : null}
              </div>

              <ClayChip tone="warning" className="self-start sm:self-auto">
                {sourceLabel}
              </ClayChip>
            </div>

            {state.lifecycle === "ERROR" && state.error ? (
              <StatusBanner error={state.error} onRetry={retryCurrent} />
            ) : null}

            {state.lifecycle === "LOADING" && !matchDetail ? (
              <div
                role="status"
                aria-live="polite"
                className="clay-card flex flex-col items-center justify-center py-14 text-center"
              >
                <Loader2
                  className="mb-3 h-6 w-6 animate-spin text-[#6850DA]"
                  aria-hidden="true"
                />
                <p className="font-display text-base font-bold text-[#20232D]">
                  {isBackendWaking
                    ? "Waking demonstration backend service (free-tier cold start may take 30–60s)…"
                    : "Loading verified synthetic replay session…"}
                </p>
                {isBackendWaking ? (
                  <p className="mt-1.5 max-w-md text-xs text-[#555B66]">
                    Preparing precomputed synthetic match state and AI explanation cache. Thank you
                    for waiting.
                  </p>
                ) : null}
              </div>
            ) : null}

            {matchDetail ? (
              <>
                {/* B. Competitive Scoreboard */}
                <ScoreboardBar matchDetail={matchDetail} state={state} />

                {/* C. Replay Transport (Directly Beneath Scoreboard, Above Lineups) */}
                <ReplayTransport
                  demoConfig={demoConfig}
                  navigation={navigation}
                  state={state}
                  onStartReplay={startReplay}
                  onPause={pause}
                  onResume={resume}
                  onRestartRound={restartRound}
                  onRestartReplay={restartReplay}
                  onPreviousRound={previousRound}
                  onNextRound={nextRound}
                  onSelectRound={(rnum) => selectRound(rnum, true)}
                  onSetSpeed={setSpeed}
                  onSeekCursor={(cursor) => void seekToCursor(cursor)}
                />

                {state.lifecycle === "MATCH_COMPLETE" ? (
                  <section
                    aria-label="Replay complete summary"
                    className="flex flex-wrap items-center justify-between gap-3 rounded-[16px] border border-[#C5E7D9] bg-[#E1F4EC] px-4 py-3 text-sm text-[#185941]"
                  >
                    <div className="flex items-center gap-2.5">
                      <CheckCircle2 className="h-5 w-5 text-[#237557]" aria-hidden="true" />
                      <div>
                        <span className="font-display font-bold">Replay complete</span>
                        <span className="ml-2 text-xs">
                          Finished all {state.orderedRoundNumbers.length || 1} synthetic rounds.
                        </span>
                      </div>
                    </div>
                    <ClayButton variant="secondary" size="sm" onClick={restartReplay}>
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Replay match</span>
                    </ClayButton>
                  </section>
                ) : null}

                {/* D. Contextual Insight Region (Eligible Reviews Only; Calm Note During Play) */}
                {state.lifecycle === "ROUND_ACTIVE" && !state.explanation ? (
                  <div className="flex items-center gap-2 px-1 text-xs text-[#555B66]">
                    <Sparkles className="h-3.5 w-3.5 text-[#6850DA]" aria-hidden="true" />
                    <span>
                      Watching round in progress — RoundLens stays quiet until the round concludes.
                    </span>
                  </div>
                ) : null}

                <InsightCard
                  matchDetail={matchDetail}
                  state={state}
                  freshGeneration={freshGeneration}
                  onOpenEvidence={() => setEvidenceOpen(true)}
                  onNextRound={nextRound}
                  onRetryExplanation={retryExplanation}
                  onRegenerateExplanation={regenerateExplanation}
                />

                {/* E. Spectator Information Region: Cohesive 2-Team Matchup + Single Event Feed */}
                <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 lg:items-start">
                  <div className="min-w-0 lg:col-span-7">
                    <TeamPanels matchDetail={matchDetail} state={state} />
                  </div>
                  <div className="min-w-0 lg:col-span-5">
                    <ObjectiveAndFeed
                      state={state}
                      teams={matchDetail.teams}
                      playerTeamById={playerTeamById}
                    />
                  </div>
                </div>
              </>
            ) : null}
              </>
            )}

            {/* F. Compact Footer */}
            <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E4E0] pt-4 text-xs text-[#555B66]">
              <span>
                {watchMode === "professional"
                  ? (roundReview.mapDetail?.source_label ??
                    "HISTORICAL PRO MATCH REVIEW — VCT REFERENCE (NO INTRA-ROUND REPLAY)")
                  : `${sourceLabel} · Professional chronological replay remains blocked pending authorization.`}
              </span>
              <div className="flex flex-wrap items-center gap-4 font-semibold text-[#20232D]">
                <button
                  type="button"
                  onClick={() => handleNavigate("explore")}
                  className="hover:text-[#6850DA] cursor-pointer"
                >
                  Explore key rounds
                </button>
                <button
                  type="button"
                  onClick={() => handleNavigate("how-it-works")}
                  className="hover:text-[#6850DA] cursor-pointer"
                >
                  How it works
                </button>
              </div>
            </footer>
          </>
        )}

        {watchMode === "replay" && matchDetail ? (
          <EvidenceDrawer
            matchDetail={matchDetail}
            state={state}
            onClose={() => setEvidenceOpen(false)}
            onHighlightEvent={highlightEvent}
          />
        ) : null}
      </main>
    </div>
  );
}
