// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { combine } from "@atlaskit/pragmatic-drag-and-drop/combine";
import { draggable, dropTargetForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { attachClosestEdge, extractClosestEdge } from "@atlaskit/pragmatic-drag-and-drop-hitbox/closest-edge";
import type { Edge } from "@atlaskit/pragmatic-drag-and-drop-hitbox/closest-edge";
import { Icon } from "@makeplane/propel/components/icon";
import { GripOutline } from "@makeplane/propel/icons";
import { DropIndicator } from "@plane/blocks/common";
import { cn } from "@plane/utils";

type Props = {
  /** Rows move only within one list. */
  listId: string;
  index: number;
  onDrop: (from: number, edge: Edge | null) => void;
  children: ReactNode;
};

/**
 * Dragged by its grip only: in a row that is dragged anywhere, as `Sortable` makes them, the mouse cannot select the
 * text of an input.
 */
export function GripRow({ listId, index, onDrop, children }: Props) {
  const row = useRef<HTMLDivElement>(null);
  const grip = useRef<HTMLSpanElement>(null);
  const [isDragged, setIsDragged] = useState(false);
  const [edge, setEdge] = useState<Edge | null>(null);
  const drop = useRef(onDrop);
  useEffect(() => {
    drop.current = onDrop;
  });

  useEffect(() => {
    if (!row.current || !grip.current) return;
    return combine(
      draggable({
        element: row.current,
        dragHandle: grip.current,
        getInitialData: () => ({ listId, index }),
        onDragStart: () => setIsDragged(true),
        onDrop: () => setIsDragged(false),
      }),
      dropTargetForElements({
        element: row.current,
        canDrop: ({ source }) => source.data.listId === listId && source.data.index !== index,
        getData: ({ input, element }) =>
          attachClosestEdge({ index }, { input, element, allowedEdges: ["top", "bottom"] }),
        onDrag: ({ self }) => setEdge(extractClosestEdge(self.data)),
        onDragLeave: () => setEdge(null),
        onDrop: ({ source, self }) => {
          setEdge(null);
          drop.current(Number(source.data.index), extractClosestEdge(self.data));
        },
      })
    );
  }, [listId, index]);

  return (
    <div ref={row} className={cn(isDragged && "opacity-25")}>
      <DropIndicator isVisible={edge === "top"} />
      <div className="flex items-center gap-1">
        {/* The menu at the end of the row moves it without a mouse. */}
        <span ref={grip} aria-hidden className="cursor-grab py-1.5">
          <Icon icon={GripOutline} tint="placeholder" />
        </span>
        {children}
      </div>
      <DropIndicator isVisible={edge === "bottom"} />
    </div>
  );
}
