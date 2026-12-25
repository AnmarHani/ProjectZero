// SPDX-License-Identifier: AGPL-3.0-only

import { cn } from "@plane/utils";

const PIECE = "#f0a92e";

type Props = { done: number; all: number; className?: string };

/** The zero of the logo, which fills up with the steps. The last one drops in the piece that makes it the logo. */
export function ProgressRing({ done, all, className }: Props) {
  const isWhole = all > 0 && done >= all;
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" className={cn("shrink-0", className)}>
      <ellipse cx="34.5" cy="26" rx="19" ry="20.3" fill="none" stroke="var(--bg-layer-3)" strokeWidth="11" />
      <ellipse
        cx="34.5"
        cy="26"
        rx="19"
        ry="20.3"
        fill="none"
        stroke="var(--bg-accent-primary)"
        strokeWidth="11"
        pathLength={1}
        strokeDasharray={`${all ? done / all : 0} 2`}
        transform="rotate(-90 34.5 26)"
        className="transition-[stroke-dasharray] duration-700 motion-reduce:transition-none"
      />
      {isWhole && <rect x="9.5" y="37" width="11" height="24" rx="5.5" fill={PIECE} className="pz-drop" />}
    </svg>
  );
}
