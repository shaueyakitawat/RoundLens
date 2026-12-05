import type { ReactNode } from "react";

interface ClaySectionHeadingProps {
  eyebrow?: string;
  title: string;
  action?: ReactNode;
  className?: string;
}

export function ClaySectionHeading({
  eyebrow,
  title,
  action,
  className = "",
}: ClaySectionHeadingProps) {
  return (
    <div className={`flex flex-wrap items-center justify-between gap-2 ${className}`.trim()}>
      <div>
        {eyebrow ? (
          <div className="text-[11px] font-bold uppercase tracking-[0.12em] text-[#7856E8]">
            {eyebrow}
          </div>
        ) : null}
        <h2 className="font-display text-sm font-bold tracking-tight text-[#24233B] sm:text-base">
          {title}
        </h2>
      </div>
      {action ? <div className="flex items-center gap-2">{action}</div> : null}
    </div>
  );
}
