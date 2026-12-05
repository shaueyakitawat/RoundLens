interface ClayProgressProps {
  value: number | null | undefined;
  max: number;
  barColorClass?: string;
  label?: string;
  className?: string;
}

export function ClayProgress({
  value,
  max,
  barColorClass = "bg-[#7856E8]",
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
      className={`h-3 w-full overflow-hidden rounded-full bg-[#E3DEEF] shadow-[inset_0_2px_5px_rgba(95,86,138,0.22),inset_0_-1px_2px_rgba(255,255,255,0.75)] ${className}`.trim()}
      role={isAvailable ? "progressbar" : undefined}
      aria-label={label}
      aria-valuenow={isAvailable ? value : undefined}
      aria-valuemin={isAvailable ? 0 : undefined}
      aria-valuemax={isAvailable ? max : undefined}
    >
      {isAvailable && pct > 0 ? (
        <div
          className={`h-full rounded-full transition-[width] duration-300 ease-out shadow-[inset_0_1.5px_2px_rgba(255,255,255,0.45)] ${barColorClass}`}
          style={{ width: `${pct}%` }}
        />
      ) : null}
    </div>
  );
}
