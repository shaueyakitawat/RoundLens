import type { HTMLAttributes, ReactNode } from "react";

export type ClayChipTone =
  | "neutral"
  | "brand"
  | "vanguard"
  | "citadel"
  | "positive"
  | "warning"
  | "error"
  | "darkNeutral";

const TONE_CLASSES: Record<ClayChipTone, string> = {
  neutral: "bg-[#EAEBE7] text-[#3B404B] border-[#DDDFDA]",
  brand: "bg-[#ECE8FF] text-[#4C35B8] border-[#DFD8FC]",
  vanguard: "bg-[#E3EAFF] text-[#22439C] border-[#CEDBFF]",
  citadel: "bg-[#FBE5E8] text-[#96334B] border-[#F4CCD3]",
  positive: "bg-[#E1F4EC] text-[#185941] border-[#C5E7D9]",
  warning: "bg-[#F9EFE0] text-[#785319] border-[#EED9B8]",
  error: "bg-[#FCE8EC] text-[#9A293F] border-[#F4C8D1]",
  darkNeutral: "bg-white/10 text-[#E6E8EE] border-white/15",
};

interface ClayChipProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: ClayChipTone;
  children: ReactNode;
}

export function ClayChip({
  tone = "neutral",
  className = "",
  children,
  ...rest
}: ClayChipProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONE_CLASSES[tone]} ${className}`.trim()}
      {...rest}
    >
      {children}
    </span>
  );
}
