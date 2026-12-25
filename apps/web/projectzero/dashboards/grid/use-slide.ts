// SPDX-License-Identifier: AGPL-3.0-only

import { useLayoutEffect, useRef } from "react";
import type { RefObject } from "react";
import { cellSize, elementOf, GAP } from "./context";
import type { TCells } from "./layout";

const TIMING = { duration: 200, easing: "cubic-bezier(0.2, 0, 0, 1)" };

/**
 * Lets widgets slide into a new cell from where they are seen. The slides add up, so a widget that is sent elsewhere
 * on its way bends off without a jump. `seen` holds where each one is seen; write to it to let one start elsewhere.
 */
export function useSlide(
  gridRef: RefObject<HTMLElement | null>,
  seen: RefObject<Map<string, TCells>>,
  cells: Map<string, TCells>,
  rowHeight: number,
  /** Another value means another grid, in which nothing slides. */
  isWide: boolean
) {
  const wasWide = useRef(isWide);

  useLayoutEffect(() => {
    const grid = gridRef.current;
    const before = seen.current;
    seen.current = cells;
    const isOther = wasWide.current !== isWide;
    wasWide.current = isWide;
    if (!grid || isOther || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const cell = cellSize(grid, rowHeight);
    const pixels = ({ w, h }: TCells) => ({
      width: `${w * Math.abs(cell.x) - GAP}px`,
      height: `${h * cell.y - GAP}px`,
    });
    for (const [id, to] of cells) {
      const from = before.get(id);
      const element = from && elementOf(grid, id);
      if (!element) continue;
      const [x, y] = [(from.x - to.x) * cell.x, (from.y - to.y) * cell.y];
      const transform = [`translate(${x}px, ${y}px)`, "translate(0px, 0px)"];
      if (x || y) element.animate({ transform }, { ...TIMING, composite: "add" });
      if (from.w !== to.w || from.h !== to.h) element.animate([pixels(from), pixels(to)], TIMING);
    }
  });
}
