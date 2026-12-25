// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { PointerEvent } from "react";

/** How far it was pulled, and whether it lands exactly there (Alt). */
export type TPull = { dx: number; dy: number; isFree: boolean };
type TStart = { pointer: number; x: number; y: number; pull?: TPull };

/** A smaller movement is a click. */
const LEAST = 3;

/** Pulls an element with the mouse, a pen or a finger. `onEnd` gets null when it goes back, as with Escape. */
export const usePull = (onPull: (pull: TPull) => void, onEnd: (pull: TPull | null) => void) => {
  const start = useRef<TStart | null>(null);
  const [isPulled, setIsPulled] = useState(false);

  const pullTo = (pull: TPull) => {
    if (!start.current) return;
    start.current.pull = pull;
    setIsPulled(true);
    onPull(pull);
  };
  const end = (pull: TPull | null | undefined) => {
    if (!start.current) return;
    const wasPulled = !!start.current.pull;
    start.current = null;
    setIsPulled(false);
    if (wasPulled) onEnd(pull ?? null);
  };

  useEffect(() => {
    if (!isPulled) return;
    const onKey = (event: KeyboardEvent) => {
      const pull = start.current?.pull;
      if (!pull) return;
      event.stopPropagation();
      event.preventDefault();
      if (event.key === "Escape") end(null);
      if (event.key === "Alt") pullTo({ ...pull, isFree: event.type === "keydown" });
    };
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("keyup", onKey, true);
    return () => {
      window.removeEventListener("keydown", onKey, true);
      window.removeEventListener("keyup", onKey, true);
    };
  });

  return {
    onPointerDown: (event: PointerEvent) => {
      if (event.button !== 0 || !event.isPrimary) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      start.current = { pointer: event.pointerId, x: event.clientX, y: event.clientY };
    },
    onPointerMove: (event: PointerEvent) => {
      if (start.current?.pointer !== event.pointerId) return;
      const [dx, dy] = [event.clientX - start.current.x, event.clientY - start.current.y];
      if (start.current.pull || Math.hypot(dx, dy) >= LEAST) pullTo({ dx, dy, isFree: event.altKey });
    },
    onPointerUp: () => end(start.current?.pull),
    onPointerCancel: () => end(null),
    onLostPointerCapture: () => end(null),
  };
};
