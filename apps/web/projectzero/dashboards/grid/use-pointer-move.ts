// SPDX-License-Identifier: AGPL-3.0-only

import type { PointerEvent } from "react";
import { cellSize, elementOf } from "./context";
import type { TPointerChange } from "./context";
import { followPointer } from "./follow-pointer";
import { between, bottom, COLUMNS, move, sameCells } from "./layout";
import type { TGridWidget } from "./layout";

/** The widget follows the pointer, and the grid shows the cell in which it will land. */
export function usePointerMove<T extends TGridWidget>(change: TPointerChange<T>) {
  const { grid: gridRef, board, rowHeight, onShow, onEnd, giveUp } = change;

  return (event: PointerEvent<HTMLElement>, id: string) => {
    const grid = gridRef.current;
    const element = elementOf(grid, id);
    const widget = board.find((candidate) => candidate.id === id);
    if (!grid || !element || !widget) return;

    const cell = cellSize(grid, rowHeight);
    const lowest = Math.max(0, ...board.filter((other) => other.id !== id).map(bottom));
    let layout: T[] | null = null;
    let { x, y } = widget;

    giveUp.current = followPointer(event, grid, {
      onMove: (by) => {
        x = between(0, widget.x + by.x / cell.x, COLUMNS - widget.w);
        y = between(0, widget.y + by.y / cell.y, lowest);
        element.style.transform = `translate(${(x - widget.x) * cell.x}px, ${(y - widget.y) * cell.y}px)`;
        const next = move(board, id, x, y);
        if (layout && sameCells(next, layout)) return;
        layout = next;
        onShow({ id, by: "move", layout });
      },
      onEnd: (isKept) => {
        element.style.transform = "";
        onEnd(id, { ...widget, x, y }, isKept ? layout : null);
      },
    });
  };
}
