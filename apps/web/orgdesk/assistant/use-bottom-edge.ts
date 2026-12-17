// SPDX-License-Identifier: AGPL-3.0-only

import { useLayoutEffect } from "react";
import type { RefObject } from "react";

/** For a bar at the bottom edge of the page: the assistant's button and the toasts stand above it. */
export function useBottomEdge(bar: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => {
    const { style } = document.documentElement;
    const observer = new ResizeObserver(() =>
      style.setProperty("--od-edge-bottom", `${bar.current?.offsetHeight ?? 0}px`)
    );
    if (bar.current) observer.observe(bar.current);
    return () => {
      observer.disconnect();
      style.removeProperty("--od-edge-bottom");
    };
  }, [bar]);
}
