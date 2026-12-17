// SPDX-License-Identifier: AGPL-3.0-only

import type { TStickyPin } from "@plane/types";

/** Left and right are those of the screen here, also in Arabic: a floating sticky stays where it was put. */
export type TSize = { width: number; height: number };
export type TBox = TSize & { left: number; top: number };
/** The edges that are pulled: -1 is left or above, 1 is right or below. */
export type TSides = { x: -1 | 0 | 1; y: -1 | 0 | 1 };

/** A sticky never comes nearer to the edge of the window than this, and the same room is left between two of them. */
const ROOM = 8;
/** From how far away it snaps. */
const REACH = 14;
export const SMALLEST: TSize = { width: 180, height: 120 };
const MOST = 0.8;
/** A folded one is as high as its top edge. */
export const TOP_EDGE = 36;

const between = (value: number, least: number, most: number) => Math.max(least, Math.min(value, most));

const largestIn = (area: TSize): TSize => ({
  width: Math.floor(area.width * MOST),
  height: Math.floor(area.height * MOST),
});

/** How far its left top corner can go. */
const free = (size: TSize, area: TSize) => ({
  x: Math.max(0, area.width - size.width - 2 * ROOM),
  y: Math.max(0, area.height - size.height - 2 * ROOM),
});

export const sizeOf = (pin: TStickyPin, area: TSize): TSize => {
  const largest = largestIn(area);
  return {
    width: between(pin.width, SMALLEST.width, largest.width),
    height: pin.folded ? TOP_EDGE : between(pin.height, SMALLEST.height, largest.height),
  };
};

/** Where a sticky stands in this window. */
export const boxOf = (pin: TStickyPin, area: TSize): TBox => {
  const size = sizeOf(pin, area);
  const { x, y } = free(size, area);
  return { left: ROOM + Math.round(pin.x * x), top: ROOM + Math.round(pin.y * y), ...size };
};

/** The share of the free space that is left of it and above it. It fits every window, and what stands in a corner
 * stays there. */
export const shareOf = (box: TBox, area: TSize): { x: number; y: number } => {
  const { x, y } = free(box, area);
  return { x: x && between((box.left - ROOM) / x, 0, 1), y: y && between((box.top - ROOM) / y, 0, 1) };
};

export const inside = (box: TBox, area: TSize): TBox => {
  const { x, y } = free(box, area);
  return { ...box, left: between(box.left, ROOM, ROOM + x), top: between(box.top, ROOM, ROOM + y) };
};

const areNear = (one: TBox, other: TBox) => {
  const reach = ROOM + REACH;
  return (
    one.left < other.left + other.width + reach &&
    other.left < one.left + one.width + reach &&
    one.top < other.top + other.height + reach &&
    other.top < one.top + one.height + reach
  );
};

/** The nearest of the places within reach, or where it is. */
const nearest = (at: number, places: number[], most: number) =>
  places
    .filter((place) => place >= ROOM && place <= ROOM + most && Math.abs(place - at) <= REACH)
    .reduce((best, place) => (Math.abs(place - at) < Math.abs(best - at) || best === at ? place : best), at);

/** Where it lands: at an edge or a corner of the window, or beside another sticky, if it is near one. */
export const snapped = (moved: TBox, others: TBox[], area: TSize): TBox => {
  const box = inside(moved, area);
  const { x, y } = free(box, area);
  const near = others.filter((other) => areNear(box, other));
  return {
    ...box,
    left: nearest(
      box.left,
      [
        ROOM,
        ROOM + x,
        ...near.flatMap(({ left, width }) => [
          left,
          left + width - box.width,
          left + width + ROOM,
          left - ROOM - box.width,
        ]),
      ],
      x
    ),
    top: nearest(
      box.top,
      [
        ROOM,
        ROOM + y,
        ...near.flatMap(({ top, height }) => [
          top,
          top + height - box.height,
          top + height + ROOM,
          top - ROOM - box.height,
        ]),
      ],
      y
    ),
  };
};

/** Pulled by an edge or a corner. The opposite edge stays where it is. */
export const resized = (box: TBox, { x, y }: TSides, dx: number, dy: number, area: TSize): TBox => {
  const largest = largestIn(area);
  const right = box.left + box.width;
  const bottom = box.top + box.height;
  const roomX = x < 0 ? right - ROOM : area.width - ROOM - box.left;
  const roomY = y < 0 ? bottom - ROOM : area.height - ROOM - box.top;
  const width = x ? between(box.width + x * dx, SMALLEST.width, Math.min(largest.width, roomX)) : box.width;
  const height = y ? between(box.height + y * dy, SMALLEST.height, Math.min(largest.height, roomY)) : box.height;
  return { left: x < 0 ? right - width : box.left, top: y < 0 ? bottom - height : box.top, width, height };
};

/** With the keys. Where there is no more room on one side, it grows to the other. */
export const grown = (box: TBox, dx: number, dy: number, area: TSize): TBox => {
  const largest = largestIn(area);
  const width = between(box.width + dx, SMALLEST.width, largest.width);
  const height = dy ? between(box.height + dy, SMALLEST.height, largest.height) : box.height;
  return inside({ ...box, width, height }, area);
};

/** Put into a corner or anywhere else, it does not hide another sticky: the top edge of that one stays free. */
export const uncovered = (put: TBox, others: TBox[], area: TSize): TBox => {
  const box = inside(put, area);
  const step = box.top + box.height / 2 > area.height / 2 ? -TOP_EDGE : TOP_EDGE;
  const isTaken = ({ left, top }: TBox) =>
    others.some((other) => Math.abs(other.left - left) < TOP_EDGE && Math.abs(other.top - top) < TOP_EDGE);
  let place = box;
  while (isTaken(place)) {
    const next = inside({ ...place, top: place.top + step }, area);
    if (next.top === place.top) return box;
    place = next;
  }
  return place;
};
