// SPDX-License-Identifier: AGPL-3.0-only

import type { PointerEvent } from "react";
import { cellSize, elementOf, GAP } from "./context";
import type { TPointerChange } from "./context";
import { followPointer } from "./follow-pointer";
import { between, COLUMNS, MAX_ROWS, resize, sameCells } from "./layout";
import type { TGridWidget } from "./layout";

export type TEdge = "end" | "bottom" | "corner";

/** The edge or the corner follows the pointer, and the grid shows the cells that the widget will take. */
export function usePointerResize<T extends TGridWidget>(change: TPointerChange<T>) {
  const { grid: gridRef, board, rowHeight, onShow, onEnd, giveUp } = change;

  return (event: PointerEvent<HTMLElement>, id: string, edge: TEdge) => {
    const grid = gridRef.current;
    const element = elementOf(grid, id);
    const widget = board.find((candidate) => candidate.id === id);
    if (!grid || !element || !widget) return;

    const cell = cellSize(grid, rowHeight);
    const { min = { w: 1, h: 1 } } = widget;
    let layout: T[] | null = null;
    let { w, h } = widget;

    giveUp.current = followPointer(event, grid, {
      onMove: (by) => {
        if (edge !== "bottom") w = Math.min(Math.max(min.w, widget.w + by.x / cell.x), COLUMNS - widget.x);
        if (edge !== "end") h = between(min.h, widget.h + by.y / cell.y, MAX_ROWS);
        element.style.width = `${w * Math.abs(cell.x) - GAP}px`;
        element.style.height = `${h * cell.y - GAP}px`;
        const next = resize(board, id, w, h);
        if (layout && sameCells(next, layout)) return;
        layout = next;
        onShow({ id, by: "resize", layout });
      },
      onEnd: (isKept) => {
        element.style.width = "";
        element.style.height = "";
        onEnd(id, { ...widget, w, h }, isKept ? layout : null);
      },
    });
  };
}
