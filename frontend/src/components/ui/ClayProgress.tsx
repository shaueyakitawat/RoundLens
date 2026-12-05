interface ClayProgressProps {
  value: number | null | undefined;
  max: number;
  barColorClass?: string;
  trackClassName?: string;
  label?: string;
  className?: string;
}

export function ClayProgress({
  value,
  max,
  barColorClass = "bg-[#6850DA]",
  trackClassName = "bg-[#E3E4E0]",
  label,
  className = "",
}: ClayProgressProps) {
  const isAvailable = typeof value === "number" && Number.isFinite(value);
  const pct =
    isAvailable && max > 0 && value > 0
      ? Math.min(100, Math.max(0, (value / max) * 100))
      : 0;

  return (
    <div
      className={`h-2.5 w-full overflow-hidden rounded-full shadow-[inset_0_1px_2px_rgba(32,35,45,0.16)] ${trackClassName} ${className}`.trim()}
      role={isAvailable ? "progressbar" : undefined}
      aria-label={label}
      aria-valuenow={isAvailable ? value : undefined}
      aria-valuemin={isAvailable ? 0 : undefined}
      aria-valuemax={isAvailable ? max : undefined}
    >
      {isAvailable && pct > 0 ? (
        <div
          className={`h-full rounded-full transition-[width] duration-300 ease-out ${barColorClass}`}
          style={{ width: `${pct}%` }}
        />
      ) : null}
    </div>
  );
}
