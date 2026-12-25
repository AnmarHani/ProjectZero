// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TChange } from "./context";
import type { TCells } from "./layout";

/** In `data-widget`, as if the outline were a widget, so that it slides as they do. */
export const OUTLINE = "outline";

/** Where the widget in the hand will land. A widget that is resized covers it, so there it stands on top. */
export function Outline({ by, cells: { x, y, w, h } }: { by: TChange["by"]; cells: TCells }) {
  const { t } = useTranslation();
  return (
    <div
      aria-hidden
      data-widget={OUTLINE}
      className={cn(
        "pointer-events-none flex animate-fade-in items-center justify-center rounded-lg border-2 border-dashed border-accent-strong text-center text-body-xs-medium text-accent-primary motion-reduce:animate-none",
        by === "move" ? "bg-accent-subtle" : "z-20"
      )}
      style={{ gridColumn: `${x + 1} / span ${w}`, gridRow: `${y + 1} / span ${h}` }}
    >
      {by === "move" && t("pz-dashboard-grid:drop_here")}
    </div>
  );
}
