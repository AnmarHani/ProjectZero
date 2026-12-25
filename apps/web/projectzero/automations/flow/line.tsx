// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { memo } from "react";
import { BaseEdge, EdgeLabelRenderer, getBezierPath, type Edge, type EdgeProps } from "@xyflow/react";
import { observer } from "mobx-react";
import { AddOutline, CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { Line } from "../model";
import { disconnect, EACH, lineKey } from "./graph";
import { useFlowStore } from "./store";

export type LineEdge = Edge<{ line: Line; isNear: boolean }, "line">;

const button =
  "grid size-5 cursor-pointer place-items-center rounded-full border border-strong bg-surface-1 text-secondary hover:border-accent-strong hover:bg-accent-subtle hover:text-accent-primary pointer-coarse:size-7";

/** Whether the shown run went along a line. */
export function wasTaken(store: ReturnType<typeof useFlowStore>, { from, port, to }: Line) {
  const isThere = store.runsOf(to).length > 0;
  // A loop names its last way only, and that once it is through. What it repeats was reached through it in any case.
  return isThere && store.runsOf(from).some((row) => row.port === port || port === EACH);
}

export const LineBetween = memo(
  observer(function LineBetween({ data, selected, ...ends }: EdgeProps<LineEdge>) {
    const { t } = useTranslation();
    const store = useFlowStore();
    const [path, x, y] = getBezierPath(ends);
    if (!data) return null;
    const { line, isNear } = data;
    const isTaken = !!store.run && wasTaken(store, line);
    const color = selected || isTaken ? "var(--border-color-accent-strong)" : "var(--border-color-strong-1)";
    return (
      <>
        <BaseEdge
          path={path}
          interactionWidth={24}
          style={{
            stroke: color,
            strokeWidth: selected || isTaken ? 2 : 1.5,
            opacity: store.run && !isTaken ? 0.4 : 1,
          }}
        />
        {!store.isLocked && (
          <EdgeLabelRenderer>
            <div
              // The canvas always runs left to right.
              dir="ltr"
              data-line={lineKey(line)}
              className={cn(
                "nodrag nopan pointer-events-auto absolute flex gap-1 transition-opacity pointer-coarse:opacity-100",
                !selected && !isNear && "opacity-0 focus-within:opacity-100 hover:opacity-100"
              )}
              style={{ transform: `translate(-50%, -50%) translate(${x}px, ${y}px)` }}
            >
              <button
                type="button"
                tabIndex={-1}
                data-add-on-line
                aria-label={t("pz-flow:add.between")}
                className={button}
                onClick={(event) => {
                  const { left, bottom } = event.currentTarget.getBoundingClientRect();
                  store.set({ adding: { spot: { line }, x: left, y: bottom } });
                }}
              >
                <AddOutline aria-hidden="true" className="size-3" />
              </button>
              {selected && (
                <button
                  type="button"
                  tabIndex={-1}
                  aria-label={t("pz-flow:line.remove")}
                  className={button}
                  onClick={() => store.change(disconnect(store.graph, line))}
                >
                  <CloseOutline aria-hidden="true" className="size-3" />
                </button>
              )}
            </div>
          </EdgeLabelRenderer>
        )}
      </>
    );
  })
);
