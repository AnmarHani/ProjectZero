// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { autoScrollForElements } from "@atlaskit/pragmatic-drag-and-drop-auto-scroll/element";
import { dropTargetForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { cn } from "@plane/utils";

type ColumnProps = {
  label: string;
  /** What the cards of this board carry as `type` when they are dragged. */
  kind: string;
  header: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  canDrop: (id: string) => boolean;
  onDrop: (id: string) => void;
};

/** A column of Plane's board that takes the cards that may go there. */
export function BoardColumn({ label, kind, header, footer, children, canDrop, onDrop }: ColumnProps) {
  const column = useRef<HTMLElement>(null);
  const [isOver, setIsOver] = useState(false);
  // The drop target is set up once and always calls the newest functions.
  const latest = useRef({ canDrop, onDrop });
  useEffect(() => {
    latest.current = { canDrop, onDrop };
  });

  useEffect(() => {
    if (!column.current) return;
    return dropTargetForElements({
      element: column.current,
      canDrop: ({ source }) => source.data.type === kind && latest.current.canDrop(String(source.data.id)),
      onDragEnter: () => setIsOver(true),
      onDragLeave: () => setIsOver(false),
      onDrop: ({ source }) => {
        setIsOver(false);
        latest.current.onDrop(String(source.data.id));
      },
    });
  }, [kind]);

  return (
    <section
      ref={column}
      aria-label={label}
      className={cn("flex max-h-full w-[336px] shrink-0 flex-col rounded-lg border border-transparent bg-layer-1 p-2", {
        "border-accent-strong bg-layer-1-hover": isOver,
      })}
    >
      <div className="flex shrink-0 items-center gap-2 px-1 py-1.5">{header}</div>
      <div className="vertical-scrollbar scrollbar-sm flex min-h-30 flex-col gap-2 overflow-y-auto py-2">
        {children}
      </div>
      {footer}
    </section>
  );
}

/** Columns side by side. The board scrolls along while a card is dragged to its edge. */
export function Board({ children }: { children: ReactNode }) {
  const board = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!board.current) return;
    return autoScrollForElements({ element: board.current });
  }, []);
  return (
    <div ref={board} className="horizontal-scrollbar scrollbar-lg flex size-full items-start gap-4 overflow-x-auto p-4">
      {children}
    </div>
  );
}
