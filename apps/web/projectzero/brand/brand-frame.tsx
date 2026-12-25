// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { cn } from "@plane/utils";
import { BrandBand } from "./brand-band";

/** The organization's band beside what a page says, as on the sign-in page. */
export function BrandFrame({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className="flex h-screen w-screen flex-col md:flex-row">
      <BrandBand />
      <div className="relative z-10 flex min-h-0 w-full flex-1 flex-col items-center overflow-hidden overflow-y-auto px-8">
        {/* The space above and below is in here, because what sticks to an edge would keep that distance too. */}
        <div className={cn("flex w-full max-w-md flex-col gap-6 pt-8 pb-10 md:pt-16", className)}>{children}</div>
      </div>
    </div>
  );
}
