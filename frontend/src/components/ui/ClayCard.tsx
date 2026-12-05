import type { HTMLAttributes, ReactNode } from "react";

export type ClaySurfaceVariant = "surface" | "elevated" | "recessed" | "insight";
export type ClayPadding = "none" | "sm" | "md" | "lg";

const VARIANT_CLASSES: Record<ClaySurfaceVariant, string> = {
  surface: "clay-card",
  elevated: "clay-elevated",
  recessed: "clay-recessed",
  insight: "clay-insight",
};

const PADDING_CLASSES: Record<ClayPadding, string> = {
  none: "",
  sm: "p-3.5",
  md: "p-4 sm:p-5",
  lg: "p-5 sm:p-6",
};

interface ClayCardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: ClaySurfaceVariant;
  padding?: ClayPadding;
  children: ReactNode;
}

export function ClayCard({
  variant = "surface",
  padding = "md",
  className = "",
  children,
  ...rest
}: ClayCardProps) {
  return (
    <div
      className={`${VARIANT_CLASSES[variant]} ${PADDING_CLASSES[padding]} ${className}`.trim()}
      {...rest}
    >
      {children}
    </div>
  );
}
