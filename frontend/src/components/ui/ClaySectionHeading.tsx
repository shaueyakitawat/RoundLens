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
          <div className="text-xs font-semibold text-[#555B66]">{eyebrow}</div>
        ) : null}
        <h2 className="font-display text-base font-bold tracking-tight text-[#20232D]">
          {title}
        </h2>
      </div>
      {action ? <div className="flex items-center gap-2">{action}</div> : null}
    </div>
  );
}
