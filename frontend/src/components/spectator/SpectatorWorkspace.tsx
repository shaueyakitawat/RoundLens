"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Loader2, RotateCcw, Sparkles } from "lucide-react";
import { StatusBanner } from "@/components/common/StatusBanner";
import { TransparencyPanel } from "@/components/evaluation/TransparencyPanel";
import { EvidenceDrawer } from "@/components/evidence/EvidenceDrawer";
import { InsightCard } from "@/components/insights/InsightCard";
import { SpectatorHeader } from "@/components/layout/SpectatorHeader";
import { ObjectiveAndFeed } from "@/components/replay/ObjectiveAndFeed";
import { PlaybackControls } from "@/components/replay/PlaybackControls";
import { ScoreboardBar } from "@/components/replay/ScoreboardBar";
import { TeamPanels } from "@/components/replay/TeamPanels";
import { IntroBanner } from "@/components/spectator/IntroBanner";
import { ClayButton } from "@/components/ui/ClayButton";
import { ClayCard } from "@/components/ui/ClayCard";
import { ClayChip } from "@/components/ui/ClayChip";
import { useReplaySession } from "@/hooks/useReplaySession";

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
    retryEvaluation,
    setEvidenceOpen,
    highlightEvent,
  } = useReplaySession();

  const [introDismissed, setIntroDismissed] = useState(false);
  const [methodologyExpanded, setMethodologyExpanded] = useState(false);

  const handleOpenEvaluation = useCallback(() => {
    setMethodologyExpanded(true);
    window.requestAnimationFrame(() => {
      document
        .getElementById("methodology-evaluation")
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }, []);

  // Keyboard shortcuts: Space (Play/Pause/Resume), Left/Right arrows (step timeline when paused)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (state.isEvidenceOpen) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === "input" || tag === "select" || tag === "textarea" || tag === "button") {
        return;
      }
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
      } else if (e.code === "ArrowRight" && state.isPaused) {
        if (state.displayedCursor < state.events.length) {
          e.preventDefault();
          void seekToCursor(state.displayedCursor + 1);
        }
      } else if (e.code === "ArrowLeft" && state.isPaused) {
        if (state.displayedCursor > 0) {
          e.preventDefault();
          void seekToCursor(state.displayedCursor - 1);
        }
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    pause,
    resume,
    seekToCursor,
    startReplay,
    state.displayedCursor,
    state.events.length,
    state.isEvidenceOpen,
    state.isPaused,
    state.lifecycle,
  ]);

  const sourceLabel =
    matchDetail?.source_label ??
    demoConfig?.source_label ??
    "SYNTHETIC REPLAY — DEMONSTRATION DATA";

  return (
    <div className="min-h-screen pb-14">
      <SpectatorHeader
        sourceLabel={sourceLabel}
        matches={matches}
        selectedMatchId={state.matchId}
        onSelectMatch={selectMatch}
        onOpenEvaluation={handleOpenEvaluation}
      />

      <main className="mx-auto mt-5 max-w-[1380px] space-y-5 px-4 sm:px-6 lg:px-8">
        {demoConfig && !introDismissed ? (
          <IntroBanner
            demoConfig={demoConfig}
            onStartReplay={() => {
              setIntroDismissed(true);
              startReplay();
            }}
            onJumpShowcase={(item) => {
              setIntroDismissed(true);
              jumpToShowcase(item);
            }}
            onDismiss={() => setIntroDismissed(true)}
          />
        ) : null}

        {state.lifecycle === "ERROR" && state.error ? (
          <StatusBanner error={state.error} onRetry={retryCurrent} />
        ) : null}

        {state.lifecycle === "LOADING" && !matchDetail ? (
          <ClayCard
            variant="surface"
            padding="lg"
            role="status"
            aria-live="polite"
            className="clay-enter flex flex-col items-center justify-center py-14 text-center"
          >
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-[18px] bg-[#E9E3FC] text-[#7856E8] shadow-[inset_0_2px_4px_rgba(255,255,255,0.9)]">
              <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
            </div>
            <p className="font-display text-base font-bold text-[#24233B]">
              {isBackendWaking
                ? "Waking demonstration backend service (free-tier cold start may take 30–60s)…"
                : "Loading verified synthetic replay session…"}
            </p>
            {isBackendWaking ? (
              <p className="mt-1.5 max-w-md text-xs leading-relaxed text-[#615D78]">
                Preparing precomputed synthetic match state and AI explanation cache. Thank you for
                waiting.
              </p>
            ) : null}
          </ClayCard>
        ) : null}

        {matchDetail ? (
          <>
            <ScoreboardBar matchDetail={matchDetail} state={state} />

            {state.lifecycle === "MATCH_COMPLETE" ? (
              <section
                aria-label="Replay complete summary"
                className="clay-enter flex flex-wrap items-center justify-between gap-3 rounded-[22px] border border-[#B8EBD8] bg-[#ECFBF5] px-4 py-3 text-sm text-[#175F4A] shadow-[0_10px_20px_-14px_rgba(37,130,103,0.28),inset_0_2px_3px_rgba(255,255,255,0.9)]"
              >
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-5 w-5 text-[#258267]" aria-hidden="true" />
                  <div>
                    <p className="font-display font-bold">Replay Completed</p>
                    <p className="text-xs text-[#175F4A]/85">
                      Finished all {state.orderedRoundNumbers.length || 1} synthetic rounds of{" "}
                      {matchDetail.display_name}.
                    </p>
                  </div>
                </div>
                <ClayButton variant="secondary" size="sm" onClick={restartReplay}>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Restart Replay</span>
                </ClayButton>
              </section>
            ) : null}

            {/* Desktop: 12-col asymmetric arena grid (7 cols focal insight+feed, 5 cols rosters, full-width transport below).
                Mobile: Insight -> Playback Controls -> Team Rosters -> Objective/Feed for crisp thumb reach. */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 lg:items-start">
              <div className="order-1 min-w-0 lg:col-span-7">
                {state.lifecycle === "ROUND_ACTIVE" && !state.explanation ? (
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-[20px] border border-white/75 bg-[#F5F2FD]/85 px-4 py-2.5 text-xs text-[#615D78] shadow-[inset_0_1.5px_3px_rgba(255,255,255,0.85),0_8px_18px_-12px_rgba(56,48,96,0.12)]">
                    <div className="flex min-w-0 items-center gap-2">
                      <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#7856E8]" aria-hidden="true" />
                      <span>
                        Monitoring live replay events — explanations stay quiet until the round
                        settles.
                      </span>
                    </div>
                    <ClayChip tone="brand">Quiet Mode</ClayChip>
                  </div>
                ) : null}

                <InsightCard
                  matchDetail={matchDetail}
                  state={state}
                  onOpenEvidence={() => setEvidenceOpen(true)}
                  onNextRound={nextRound}
                  onRetryExplanation={retryExplanation}
                />

                <div className="hidden lg:mt-5 lg:block">
                  <ObjectiveAndFeed state={state} />
                </div>
              </div>

              <div className="order-3 min-w-0 lg:order-2 lg:col-span-5">
                <TeamPanels matchDetail={matchDetail} state={state} />
              </div>

              <div className="order-2 min-w-0 lg:order-3 lg:col-span-12">
                <PlaybackControls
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
                  onJumpShowcase={jumpToShowcase}
                />
              </div>

              <div className="order-4 min-w-0 lg:hidden">
                <ObjectiveAndFeed state={state} />
              </div>
            </div>
          </>
        ) : null}

        <TransparencyPanel
          demoConfig={demoConfig}
          evaluation={evaluation}
          evaluationError={evaluationError}
          expanded={methodologyExpanded}
          onToggle={() => setMethodologyExpanded((prev) => !prev)}
          onRefresh={retryEvaluation}
        />

        {matchDetail ? (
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
