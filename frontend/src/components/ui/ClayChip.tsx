import type { HTMLAttributes, ReactNode } from "react";

export type ClayChipTone =
  | "neutral"
  | "brand"
  | "vanguard"
  | "citadel"
  | "positive"
  | "warning"
  | "error";

const TONE_CLASSES: Record<ClayChipTone, string> = {
  neutral: "bg-[#EAE5F5] text-[#4C4766] border-white/80",
  brand: "bg-[#E4DCFF] text-[#4F32B3] border-white/85",
  vanguard: "bg-[#DAE5FF] text-[#244AA8] border-white/85",
  citadel: "bg-[#F9DCE5] text-[#A22B4A] border-white/85",
  positive: "bg-[#C7F1E2] text-[#175F4A] border-white/85",
  warning: "bg-[#FAE1AF] text-[#7A4C0E] border-white/85",
  error: "bg-[#F9D9E1] text-[#9E2843] border-white/85",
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
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide shadow-[inset_0_1px_2px_rgba(255,255,255,0.8),0_3px_8px_-5px_rgba(45,38,85,0.22)] ${TONE_CLASSES[tone]} ${className}`.trim()}
      {...rest}
    >
      {children}
    </span>
  );
}
