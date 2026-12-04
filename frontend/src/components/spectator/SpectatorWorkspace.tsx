"use client";

import { CheckCircle2, Loader2, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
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

  const handleOpenEvaluation = useCallback(() => {
    document
      .getElementById("methodology-evaluation")
      ?.scrollIntoView({ behavior: "smooth" });
  }, []);

  // Keyboard shortcuts for spectator transport when not focused on form controls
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
        if (state.lifecycle === "READY") {
          startReplay();
        } else if (state.lifecycle === "ROUND_ACTIVE" || state.lifecycle === "BUY_PHASE") {
          if (state.isPaused) {
            resume();
          } else {
            pause();
          }
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [pause, resume, startReplay, state.isEvidenceOpen, state.isPaused, state.lifecycle]);

  const sourceLabel =
    matchDetail?.source_label ??
    demoConfig?.source_label ??
    "SYNTHETIC REPLAY — DEMONSTRATION DATA";

  return (
    <div className="min-h-screen bg-[#0B0D12] text-[#F3F4F6]">
      <SpectatorHeader
        sourceLabel={sourceLabel}
        matches={matches}
        selectedMatchId={state.matchId}
        onSelectMatch={selectMatch}
        onOpenEvaluation={handleOpenEvaluation}
      />

      <main className="mx-auto max-w-7xl space-y-4 px-4 py-5 sm:px-6">
        {demoConfig && !introDismissed && (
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
        )}

        {state.lifecycle === "ERROR" && state.error && (
          <StatusBanner error={state.error} onRetry={retryCurrent} />
        )}

        {state.lifecycle === "LOADING" && !matchDetail && (
          <div
            role="status"
            aria-live="polite"
            className="flex flex-col items-center justify-center gap-2 rounded-xl border border-[#262D3B] bg-[#141820] p-12 text-center text-sm text-[#9CA3AF]"
          >
            <div className="flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin text-[#FF4655]" aria-hidden="true" />
              <span>
                {isBackendWaking
                  ? "Waking demonstration backend service (free-tier cold start may take 30–60s)…"
                  : "Loading verified synthetic replay session…"}
              </span>
            </div>
            {isBackendWaking && (
              <p className="max-w-md text-xs text-[#9CA3AF]/80">
                Preparing precomputed synthetic match state and AI explanation cache. Thank you for waiting.
              </p>
            )}
          </div>
        )}

        {matchDetail && (
          <>
            <ScoreboardBar matchDetail={matchDetail} state={state} />

            {state.lifecycle === "MATCH_COMPLETE" && (
              <section
                aria-label="Replay complete summary"
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-4 text-sm text-emerald-100"
              >
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-5 w-5 text-emerald-300" aria-hidden="true" />
                  <div>
                    <p className="font-semibold">Replay Completed</p>
                    <p className="text-xs text-emerald-200/80">
                      Finished all {state.orderedRoundNumbers.length || 1} synthetic rounds of{" "}
                      {matchDetail.display_name}.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={restartReplay}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500/20 px-3 py-1.5 text-xs font-semibold text-emerald-100 hover:bg-emerald-500/30"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Restart Replay
                </button>
              </section>
            )}

            <InsightCard
              matchDetail={matchDetail}
              state={state}
              onOpenEvidence={() => setEvidenceOpen(true)}
              onNextRound={nextRound}
              onRetryExplanation={retryExplanation}
            />

            <TeamPanels matchDetail={matchDetail} state={state} />

            <ObjectiveAndFeed state={state} />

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
          </>
        )}

        <TransparencyPanel
          demoConfig={demoConfig}
          evaluation={evaluation}
          evaluationError={evaluationError}
          onRefresh={retryEvaluation}
        />

        {matchDetail && (
          <EvidenceDrawer
            matchDetail={matchDetail}
            state={state}
            onClose={() => setEvidenceOpen(false)}
            onHighlightEvent={highlightEvent}
          />
        )}
      </main>
    </div>
  );
}
