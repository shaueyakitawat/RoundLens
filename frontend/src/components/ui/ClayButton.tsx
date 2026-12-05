import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ClayButtonVariant = "primary" | "secondary" | "soft" | "ghost" | "danger";
export type ClayButtonSize = "xs" | "sm" | "md" | "lg";

const VARIANT_CLASSES: Record<ClayButtonVariant, string> = {
  primary: "clay-primary text-white font-semibold",
  secondary: "clay-button text-[#24233B] font-semibold",
  soft: "bg-[#E9E3FC] text-[#5335B8] border border-white/80 shadow-[inset_0_2px_4px_rgba(255,255,255,0.85),0_8px_16px_-10px_rgba(83,53,184,0.3)] hover:bg-[#E0D7FB] font-semibold transition-all duration-150",
  ghost:
    "bg-transparent text-[#615D78] hover:bg-[#E8E3F6] hover:text-[#24233B] border border-transparent font-medium transition-colors duration-150",
  danger:
    "bg-[#F9D9E1] text-[#9E2843] border border-white/80 shadow-[inset_0_2px_3px_rgba(255,255,255,0.8),0_8px_16px_-10px_rgba(185,56,85,0.28)] hover:bg-[#F5CAD5] font-semibold transition-all duration-150",
};

const SIZE_CLASSES: Record<ClayButtonSize, string> = {
  xs: "min-h-8 px-2.5 py-1 text-xs rounded-full",
  sm: "min-h-9 px-3.5 py-1.5 text-xs rounded-full",
  md: "min-h-11 px-4 py-2 text-sm rounded-full",
  lg: "min-h-12 px-5 py-2.5 text-sm rounded-full",
};

interface ClayButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ClayButtonVariant;
  size?: ClayButtonSize;
  children: ReactNode;
}

export function ClayButton({
  variant = "secondary",
  size = "md",
  className = "",
  type = "button",
  children,
  ...rest
}: ClayButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 whitespace-nowrap cursor-pointer disabled:cursor-not-allowed disabled:opacity-45 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`.trim()}
      {...rest}
    >
      {children}
    </button>
  );
}
