import type { ReactNode } from "react";

interface ClayMetricProps {
  label: string;
  value: ReactNode;
  sublabel?: string;
  tone?: "neutral" | "brand" | "positive" | "warning" | "vanguard" | "citadel";
  className?: string;
}

const TONE_MAP = {
  neutral: "bg-[#F8F8F6] border-[#E3E4E0] text-[#20232D]",
  brand: "bg-[#F5F2FF] border-[#DFD8FC] text-[#4C35B8]",
  positive: "bg-[#EDF8F3] border-[#C5E7D9] text-[#185941]",
  warning: "bg-[#FBF5EA] border-[#EED9B8] text-[#785319]",
  vanguard: "bg-[#EFF3FF] border-[#CEDBFF] text-[#22439C]",
  citadel: "bg-[#FDF0F3] border-[#F4CCD3] text-[#96334B]",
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
      className={`rounded-[14px] border px-3.5 py-2.5 ${TONE_MAP[tone]} ${className}`.trim()}
    >
      <div className="text-xs font-medium text-[#555B66]">{label}</div>
      <div className="mt-1 font-display text-lg font-bold tabular-nums">{value}</div>
      {sublabel ? <div className="mt-0.5 text-xs text-[#555B66]">{sublabel}</div> : null}
    </div>
  );
}
