"use client";

import { BookOpen, Compass, PlayCircle } from "lucide-react";
import type { AppDestination } from "@/lib/formatting/presentation";

interface SpectatorHeaderProps {
  activeDestination: AppDestination;
  onNavigate: (destination: AppDestination) => void;
}

const NAV_ITEMS: Array<{
  id: AppDestination;
  label: string;
  Icon: typeof PlayCircle;
}> = [
  { id: "watch", label: "Watch", Icon: PlayCircle },
  { id: "explore", label: "Explore", Icon: Compass },
  { id: "how-it-works", label: "How it works", Icon: BookOpen },
];

export function SpectatorHeader({
  activeDestination,
  onNavigate,
}: SpectatorHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-[#E3E4E0] bg-white/95 backdrop-blur-xs">
      <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8">
        {/* Left: Brand Logo & Wordmark */}
        <button
          type="button"
          onClick={() => onNavigate("watch")}
          className="flex items-center gap-2.5 text-left cursor-pointer"
        >
          <div
            aria-hidden="true"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[11px] bg-gradient-to-br from-[#7B64E8] to-[#533CC0] shadow-[0_6px_14px_-4px_rgba(83,60,192,0.45),inset_0_1.5px_2px_rgba(255,255,255,0.35)]"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <circle
                cx="12"
                cy="12"
                r="7.8"
                stroke="rgba(255,255,255,0.92)"
                strokeWidth="2"
              />
              <path
                d="M7.2 14C8.8 10.6 11.6 9.3 15.6 9.3"
                stroke="#C5E7D9"
                strokeWidth="2.1"
                strokeLinecap="round"
              />
              <circle cx="15.6" cy="9.3" r="2.1" fill="#FFFFFF" />
            </svg>
          </div>
          <span className="font-display text-xl font-extrabold tracking-tight text-[#20232D] sm:text-[22px]">
            RoundLens
          </span>
        </button>

        {/* Center/Right: Clean First-Class Navigation (All 3 Visible on Mobile & Desktop) */}
        <nav
          aria-label="Primary navigation"
          className="inline-flex items-center gap-1 rounded-full border border-[#E3E4E0] bg-[#EAEBE7] p-1 shadow-[inset_0_1.5px_3px_rgba(32,35,45,0.09)]"
        >
          {NAV_ITEMS.map(({ id, label, Icon }) => {
            const active = activeDestination === id;
            return (
              <button
                key={id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => onNavigate(id)}
                className={`inline-flex min-h-9 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold transition-all cursor-pointer sm:px-4 ${
                  active
                    ? "clay-primary text-white"
                    : "text-[#555B66] hover:bg-white/70 hover:text-[#20232D]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
