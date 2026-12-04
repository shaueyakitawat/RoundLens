"use client";

import { AlertTriangle, RefreshCw, ShieldAlert } from "lucide-react";
import type { ReplayErrorState } from "@/lib/replay/stateMachine";

interface StatusBannerProps {
  error: ReplayErrorState;
  onRetry?: () => void;
  compact?: boolean;
}

export function StatusBanner({ error, onRetry, compact = false }: StatusBannerProps) {
  const isPermission = error.status === 403 || error.errorCode === "PERMISSION_DENIED";
  const isRateLimited = error.status === 429 || error.errorCode === "RATE_LIMITED";

  return (
    <div
      role="alert"
      className={`rounded-lg border ${
        isPermission
          ? "border-amber-500/40 bg-amber-500/10 text-amber-100"
          : "border-[#FF4655]/40 bg-[#FF4655]/10 text-[#F3F4F6]"
      } ${compact ? "p-3 text-sm" : "p-5"}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          {isPermission ? (
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" aria-hidden="true" />
          ) : (
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#FF4655]" aria-hidden="true" />
          )}
          <div className="space-y-1">
            <p className="font-medium">
              {isRateLimited
                ? "Rate limit reached — please wait a moment before retrying."
                : isPermission
                ? "Restricted dataset access denied."
                : "Unable to load replay data"}
            </p>
            <p className="text-sm text-[#D1D5DB]">{error.message}</p>
            <p className="font-mono text-xs text-[#9CA3AF]">
              Code: {error.errorCode}
              {error.requestId ? ` · Request ID: ${error.requestId}` : ""}
            </p>
          </div>
        </div>
        {onRetry && !isPermission && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#262D3B] bg-[#1B202A] px-3 py-1.5 text-xs font-medium text-[#F3F4F6] hover:border-[#FF4655]/60 hover:bg-[#232936] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FF4655]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry
          </button>
        )}
      </div>
    </div>
  );
}
