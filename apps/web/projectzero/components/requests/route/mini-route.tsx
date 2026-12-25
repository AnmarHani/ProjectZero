// SPDX-License-Identifier: AGPL-3.0-only

import { cn } from "@plane/utils";
import type { TRequestRow } from "../types";

/** The approval steps as a row of marks, beside words that say the same. */
export function ProjectZeroMiniRoute({ step: { number, of } }: { step: NonNullable<TRequestRow["pz"]["step"]> }) {
  return (
    <span aria-hidden="true" className="inline-flex shrink-0 items-center gap-0.5">
      {Array.from({ length: of }, (_, at) => at + 1).map((each) => (
        <span
          key={each}
          className={cn("h-1 w-2 rounded-xs", {
            "bg-accent-primary": each < number,
            "h-2 w-2.5 border border-accent-strong": each === number,
            "border border-strong-1": each > number,
          })}
        />
      ))}
    </span>
  );
}
