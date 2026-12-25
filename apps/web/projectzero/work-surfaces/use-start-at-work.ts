// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef } from "react";
import type { RefObject } from "react";

/** A phone shows one column of a board. It opens at the first column that holds something, once the items are there. */
export function useStartAtWork(container: RefObject<HTMLDivElement | null>, items: unknown) {
  const hasStarted = useRef(false);
  useEffect(() => {
    if (!items || hasStarted.current) return;
    const columns = [...(container.current?.querySelectorAll<HTMLElement>("[data-column-items]") ?? [])];
    const first = columns.findIndex(({ dataset }) => dataset.columnItems !== "0");
    if (first < 0) return;
    hasStarted.current = true;
    if (first > 0 && window.matchMedia("(max-width: 767px)").matches)
      columns[first].scrollIntoView({ inline: "center", block: "nearest" });
  }, [container, items]);
}
