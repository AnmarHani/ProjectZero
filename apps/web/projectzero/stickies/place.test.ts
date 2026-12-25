// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TStickyPin } from "@plane/types";
import { boxOf, grown, inside, resized, shareOf, snapped, uncovered } from "./place";
import type { TBox } from "./place";

const LAPTOP = { width: 1440, height: 900 };
const SMALL = { width: 800, height: 600 };

const pin = (values: Partial<TStickyPin> = {}): TStickyPin => ({
  x: 0,
  y: 0,
  width: 280,
  height: 240,
  order: 0,
  folded: false,
  ...values,
});
const box = (left: number, top: number, width = 200, height = 200): TBox => ({ left, top, width, height });

test("the same share of the window stands in the same corner of every screen", () => {
  assert.deepEqual(boxOf(pin(), LAPTOP), box(8, 8, 280, 240));
  assert.deepEqual(boxOf(pin({ x: 1, y: 1 }), LAPTOP), box(1152, 652, 280, 240));
  assert.deepEqual(boxOf(pin({ x: 1, y: 1 }), SMALL), box(512, 352, 280, 240));
  assert.deepEqual(boxOf(pin({ x: 0.5, y: 0.5 }), SMALL), box(260, 180, 280, 240));
});

test("a place becomes a share and the same place again", () => {
  for (const place of [box(8, 8), box(333, 471), box(1232, 692)]) {
    assert.deepEqual(boxOf(pin({ ...shareOf(place, LAPTOP), width: 200, height: 200 }), LAPTOP), place);
  }
});

test("a sticky is never larger than 80 percent of the window and never smaller than it can be read", () => {
  assert.deepEqual(boxOf(pin({ width: 2000, height: 2000 }), SMALL), box(8, 8, 640, 480));
  assert.deepEqual(boxOf(pin({ width: 10, height: 10 }), SMALL), box(8, 8, 180, 120));
  assert.equal(boxOf(pin({ folded: true, height: 400 }), SMALL).height, 36);
});

test("it stays inside the window, however far it is moved", () => {
  assert.deepEqual(inside(box(-500, -500), SMALL), box(8, 8));
  assert.deepEqual(inside(box(5000, 5000), SMALL), box(592, 392));
  assert.deepEqual(shareOf(box(5000, -20), SMALL), { x: 1, y: 0 });
});

test("a window that is too small for it has no free space to share", () => {
  const tiny = { width: 180, height: 100 };
  assert.deepEqual(shareOf(box(8, 8), tiny), { x: 0, y: 0 });
  assert.deepEqual(inside(box(50, 50), tiny), box(8, 8));
});

test("near an edge or a corner it snaps to it", () => {
  assert.deepEqual(snapped(box(20, 300), [], LAPTOP), box(8, 300));
  assert.deepEqual(snapped(box(1225, 683), [], LAPTOP), box(1232, 692));
  assert.deepEqual(snapped(box(40, 300), [], LAPTOP), box(40, 300));
});

test("next to another one it snaps beside it and in line with it", () => {
  const other = box(400, 300);
  assert.deepEqual(snapped(box(615, 309), [other], LAPTOP), box(608, 300));
  assert.deepEqual(snapped(box(185, 290), [other], LAPTOP), box(192, 300));
  assert.deepEqual(snapped(box(393, 515), [other], LAPTOP), box(400, 508));
  assert.deepEqual(snapped(box(509, 515, 100, 200), [other], LAPTOP), box(500, 508, 100, 200));
  // Far away from it, the same line means nothing.
  assert.deepEqual(snapped(box(900, 309), [other], LAPTOP), box(900, 309));
});

test("it does not snap to a place outside the window", () => {
  assert.deepEqual(snapped(box(100, 300), [box(195, 300)], LAPTOP), box(100, 300));
});

test("pulled by an edge, the other edge stays", () => {
  assert.deepEqual(resized(box(400, 300), { x: 1, y: 0 }, 50, 70, LAPTOP), box(400, 300, 250, 200));
  assert.deepEqual(resized(box(400, 300), { x: -1, y: -1 }, -50, -70, LAPTOP), box(350, 230, 250, 270));
  assert.deepEqual(resized(box(400, 300), { x: -1, y: -1 }, 500, 500, LAPTOP), box(420, 380, 180, 120));
  assert.deepEqual(resized(box(1100, 300), { x: 1, y: 1 }, 5000, 5000, LAPTOP), box(1100, 300, 332, 592));
  assert.deepEqual(resized(box(100, 8), { x: 1, y: 1 }, 5000, 5000, LAPTOP), box(100, 8, 1152, 720));
});

test("with the keys it also grows in a corner", () => {
  assert.deepEqual(grown(box(1232, 692), 8, 0, LAPTOP), box(1224, 692, 208, 200));
  assert.deepEqual(grown(box(8, 8), 0, -100, LAPTOP), box(8, 8, 200, 120));
  assert.deepEqual(grown(box(8, 8, 200, 36), 8, 0, LAPTOP), box(8, 8, 208, 36));
});

test("in a corner that is taken, the top edge of the other one stays free", () => {
  assert.deepEqual(uncovered(box(8, 8), [], LAPTOP), box(8, 8));
  assert.deepEqual(uncovered(box(8, 8), [box(8, 8), box(8, 44)], LAPTOP), box(8, 80));
  assert.deepEqual(uncovered(box(8, 692), [box(8, 692)], LAPTOP), box(8, 656));
});
