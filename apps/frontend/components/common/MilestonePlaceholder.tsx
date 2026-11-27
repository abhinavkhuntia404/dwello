import React from "react";

interface MilestonePlaceholderProps {
  title: string;
  subtitle: string;
  milestone: string;
  capabilities: string[];
}

export function MilestonePlaceholder({
  title,
  subtitle,
  milestone,
  capabilities,
}: MilestonePlaceholderProps) {
  return (
    <div className="space-y-6">
      <div className="border-b border-neutral-border pb-4">
        <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          <span>{milestone}</span>
          <span>·</span>
          <span>AWAITING ENGINE INITIALIZATION</span>
        </div>
        <h1 className="mt-1 text-[24px] font-medium tracking-[-0.3px] text-deep-graphite">
          {title}
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">{subtitle}</p>
      </div>

      <div className="bg-clean-white border border-neutral-border rounded-[8px] p-6 space-y-4">
        <div className="text-[12px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Planned Backend Integration
        </div>
        <ul className="space-y-2 text-[14px] text-deep-graphite">
          {capabilities.map((cap) => (
            <li key={cap} className="flex items-start gap-2.5">
              <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-muted-steel-blue shrink-0" />
              <span>{cap}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
