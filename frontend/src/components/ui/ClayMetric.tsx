import type { ReactNode } from "react";

interface ClayMetricProps {
  label: string;
  value: ReactNode;
  sublabel?: string;
  tone?: "neutral" | "brand" | "positive" | "warning" | "vanguard" | "citadel";
  className?: string;
}

const TONE_MAP = {
  neutral: "bg-[#FFFFFF] text-[#24233B]",
  brand: "bg-[#F4F0FF] text-[#4D30AD]",
  positive: "bg-[#EEFBF6] text-[#175F4A]",
  warning: "bg-[#FFF8EA] text-[#7A4C0E]",
  vanguard: "bg-[#F1F5FF] text-[#244AA8]",
  citadel: "bg-[#FFF2F5] text-[#A22B4A]",
} as const;

export function ClayMetric({
  label,
  value,
  sublabel,
  tone = "neutral",
  className = "",
}: ClayMetricProps) {
  return (
    <div
      className={`rounded-[18px] border border-white/90 px-3.5 py-2.5 shadow-[0_8px_18px_-10px_rgba(56,48,96,0.16),inset_0_2px_3px_rgba(255,255,255,0.92)] ${TONE_MAP[tone]} ${className}`.trim()}
    >
      <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6C6684]">
        {label}
      </div>
      <div className="mt-0.5 font-mono text-base font-bold tabular-nums">{value}</div>
      {sublabel ? (
        <div className="mt-0.5 text-[11px] text-[#615D78]">{sublabel}</div>
      ) : null}
    </div>
  );
}
