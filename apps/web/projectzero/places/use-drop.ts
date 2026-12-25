// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { dropTargetForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import type { ElementDropTargetEventBasePayload } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { useMoveDialog } from "./move-dialog";
import { dropOf, reorders } from "./tree";
import type { TSide } from "./tree";
import { useTree } from "./use-tree";

/** What may be dropped in the tree: its own rows, and Plane's rows of the shared projects. */
export const PLACES = "PLACES";
const DRAGGED = new Set([PLACES, "PROJECTS"]);

/**
 * Makes the element of `ref` a place to drop something on. `sideAt` gets the height of the pointer in it, from 0 to 1.
 * `side` is where the thing would go now, and null while it may not go there.
 */
export function useDrop(id: string, sideAt: (height: number) => TSide) {
  const ref = useRef<HTMLDivElement>(null);
  const open = useMoveDialog();
  const { tree, move } = useTree();
  const [side, setSide] = useState<TSide | null>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element || !tree) return;
    const find = ({ source, location }: ElementDropTargetEventBasePayload) => {
      const { top, height } = element.getBoundingClientRect();
      const there = sideAt((location.current.input.clientY - top) / height);
      const to = dropOf(tree, String(source.data.id), id, there);
      return to && { there, to };
    };
    return dropTargetForElements({
      element,
      canDrop: ({ source }) => DRAGGED.has(String(source.data.dragInstanceId)),
      onDrag: (event) => setSide(find(event)?.there ?? null),
      onDragLeave: () => setSide(null),
      onDrop: (event) => {
        setSide(null);
        const found = find(event);
        if (!found) return;
        if (reorders(tree, found.to)) void move(found.to);
        else open(found.to.id, found.to);
      },
    });
  }, [id, sideAt, tree, move, open]);

  return { ref, side };
}
