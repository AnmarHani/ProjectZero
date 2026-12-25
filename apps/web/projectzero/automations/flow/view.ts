// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useReactFlow } from "@xyflow/react";
import { tidy } from "./graph";
import { useFlowStore } from "./store";

export const FIT = { padding: 0.1, maxZoom: 1, minZoom: 0.4 };
export const calm = () => (window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 250);

/** What moves the drawing as a whole. */
export function useView() {
  const store = useFlowStore();
  const flow = useReactFlow();
  const fit = () => void flow.fitView({ ...FIT, duration: calm() });
  const tidyUp = () => {
    const heights = Object.fromEntries(flow.getNodes().map(({ id, measured }) => [id, measured?.height ?? 100]));
    store.change(tidy(store.graph, store.kinds, heights));
    requestAnimationFrame(fit);
  };
  return { fit, tidyUp };
}

/** The key of the line at a place, or of the `+` in the middle of it. */
export const lineAt = (place: EventTarget) => {
  const drawn = place as Element;
  return (
    drawn.closest<HTMLElement>("[data-line]")?.dataset.line ??
    drawn.closest<SVGElement>(".react-flow__edge")?.dataset.id ??
    null
  );
};
