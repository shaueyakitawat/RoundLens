"use client";

import { AlertTriangle, RefreshCw, ShieldAlert } from "lucide-react";
import { ClayButton } from "@/components/ui/ClayButton";
import type { ReplayErrorState } from "@/lib/replay/stateMachine";

interface StatusBannerProps {
  error: ReplayErrorState;
  onRetry?: () => void;
  compact?: boolean;
}

export function StatusBanner({ error, onRetry, compact = false }: StatusBannerProps) {
  const isPermission = error.status === 403 || error.errorCode === "PERMISSION_DENIED";
  const isRateLimited = error.status === 429 || error.errorCode === "RATE_LIMITED";

  const surfaceClass =
    isPermission || isRateLimited
      ? "border-[#F8D89B] bg-[#FFF7E8] text-[#7A4C0E]"
      : "border-[#F4C2CE] bg-[#FFF1F4] text-[#9E2843]";

  return (
    <div
      role="alert"
      className={`clay-enter rounded-[20px] border shadow-[0_10px_20px_-14px_rgba(56,48,96,0.22),inset_0_2px_3px_rgba(255,255,255,0.85)] ${surfaceClass} ${
        compact ? "p-3.5 text-xs" : "p-4 sm:p-5 text-sm"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          {isPermission ? (
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          ) : (
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          )}
          <div className="space-y-1">
            <p className="font-bold">
              {isRateLimited
                ? "Rate limit reached — please wait a moment before retrying."
                : isPermission
                  ? "Restricted dataset access denied."
                  : "Unable to load replay data"}
            </p>
            <p className="text-xs leading-relaxed opacity-90">{error.message}</p>
            <p className="font-mono text-[11px] opacity-80">
              Code: {error.errorCode}
              {error.requestId ? ` · Request ID: ${error.requestId}` : ""}
            </p>
          </div>
        </div>

        {onRetry && !isPermission ? (
          <ClayButton variant="secondary" size="sm" onClick={onRetry}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </ClayButton>
        ) : null}
      </div>
    </div>
  );
}
