// SPDX-License-Identifier: AGPL-3.0-only

import type { PointerEvent } from "react";
import { between } from "./layout";

/** A press that moves less than this is a click. In pixels, as are the others. */
const SLACK = 4;
/** How near to the edge of the page's scroll area the pointer makes it scroll. */
const EDGE = 64;
const FASTEST = 16;

type TDistance = { x: number; y: number };

type TFollower = {
  /** How far the pointer went on the grid, with what was scrolled since. */
  onMove: (by: TDistance) => void;
  /** `isKept` is false when the person gave up. Not called for a click. */
  onEnd: (isKept: boolean) => void;
};

const scrollAreaOf = (element: HTMLElement): Element => {
  for (let area = element.parentElement; area; area = area.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(area).overflowY)) return area;
  }
  return document.documentElement;
};

/** Follows the pointer that was just pressed until it is released, or Escape is pressed. Returns a way to give up. */
export function followPointer(
  { currentTarget: handle, pointerId, clientX: startX, clientY: startY }: PointerEvent<HTMLElement>,
  grid: HTMLElement,
  { onMove, onEnd }: TFollower
) {
  const listening = new AbortController();
  const { signal } = listening;
  const area = scrollAreaOf(grid);
  const origin = grid.getBoundingClientRect();
  let at = { x: startX, y: startY };
  let hasMoved = false;
  let frame = 0;

  const follow = () => {
    const { left, top } = grid.getBoundingClientRect();
    onMove({ x: at.x - startX + origin.left - left, y: at.y - startY + origin.top - top });
  };

  const scroll = () => {
    const { top, bottom } = area.getBoundingClientRect();
    // Not where it was pressed, or a widget that stands near the edge would run away when it is picked up.
    const above = at.y - Math.min(Math.max(top, 0) + EDGE, startY);
    const below = at.y - Math.max(Math.min(bottom, window.innerHeight) - EDGE, startY);
    const depth = above < 0 ? above : Math.max(below, 0);
    if (depth) area.scrollTop += between(-FASTEST, depth / 4, FASTEST);
    frame = requestAnimationFrame(scroll);
  };

  const end = (isKept: boolean) => {
    if (signal.aborted) return;
    listening.abort();
    cancelAnimationFrame(frame);
    if (handle.hasPointerCapture(pointerId)) handle.releasePointerCapture(pointerId);
    if (hasMoved) onEnd(isKept);
  };

  const on = <K extends keyof WindowEventMap>(type: K, listener: (event: WindowEventMap[K]) => void) =>
    window.addEventListener(type, listener, { signal, capture: true });

  handle.setPointerCapture(pointerId);
  on("pointermove", (event) => {
    if (event.pointerId !== pointerId) return;
    at = { x: event.clientX, y: event.clientY };
    if (!hasMoved) {
      if (Math.hypot(at.x - startX, at.y - startY) < SLACK) return;
      hasMoved = true;
      frame = requestAnimationFrame(scroll);
    }
    follow();
  });
  on("scroll", () => {
    if (hasMoved) follow();
  });
  on("pointerup", (event) => {
    if (event.pointerId === pointerId) end(true);
  });
  on("pointercancel", (event) => {
    if (event.pointerId === pointerId) end(false);
  });
  on("keydown", (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    end(false);
  });

  return () => end(false);
}
