// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { compact, move, place, resize, sameCells, step, toColumn } from "./layout";
import type { TGridWidget } from "./layout";

type TBoard = Record<string, [x: number, y: number, w: number, h: number]>;

const board = (cells: TBoard): TGridWidget[] => Object.entries(cells).map(([id, [x, y, w, h]]) => ({ id, x, y, w, h }));

const is = (widgets: TGridWidget[], cells: TBoard) =>
  assert.deepEqual(Object.fromEntries(widgets.map(({ id, x, y, w, h }) => [id, [x, y, w, h]])), cells);

/** The same numbers in every run. */
const dice = (seed: number) => {
  let state = seed;
  return (sides: number) => {
    state = (state * 48271) % 2147483647;
    return state % sides;
  };
};

const anyBoard = (roll: (sides: number) => number, count: number): TGridWidget[] =>
  compact(
    Array.from({ length: count }, (_, i) => {
      const w = 1 + roll(12);
      return { id: `${i}`, x: roll(13 - w), y: roll(20), w, h: 1 + roll(5) };
    })
  );

const isTidy = (widgets: TGridWidget[]) => {
  for (const a of widgets) {
    assert.ok(a.x >= 0 && a.y >= 0 && a.x + a.w <= 12, `${a.id} is outside`);
    for (const b of widgets)
      assert.ok(
        a === b || a.x >= b.x + b.w || b.x >= a.x + a.w || a.y >= b.y + b.h || b.y >= a.y + a.h,
        `${a.id} and ${b.id} overlap`
      );
  }
  assert.ok(sameCells(compact(widgets), widgets), "a gap is left");
};

test("a moved widget takes its cell and pushes down what it covers", () => {
  const widgets = board({ a: [0, 0, 3, 2], b: [3, 0, 3, 2], c: [6, 0, 6, 2] });
  is(move(widgets, "a", 3, 0), { a: [3, 0, 3, 2], b: [3, 2, 3, 2], c: [6, 0, 6, 2] });
});

test("what is pushed pushes on", () => {
  const widgets = board({ a: [6, 0, 6, 1], b: [0, 0, 6, 2], c: [0, 2, 6, 1], d: [0, 3, 6, 3] });
  is(move(widgets, "a", 0, 0), { a: [0, 0, 6, 1], b: [0, 1, 6, 2], c: [0, 3, 6, 1], d: [0, 4, 6, 3] });
});

test("a widget changes places with the one below or above it from half of its height on", () => {
  const widgets = board({ a: [0, 0, 6, 2], b: [0, 2, 6, 4] });
  is(move(widgets, "a", 0, 1.9), { a: [0, 0, 6, 2], b: [0, 2, 6, 4] });
  const swapped = { a: [0, 4, 6, 2], b: [0, 0, 6, 4] } satisfies TBoard;
  is(move(widgets, "a", 0, 2.1), swapped);
  is(move(board(swapped), "a", 0, 2.1), swapped);
  is(move(board(swapped), "a", 0, 1.9), { a: [0, 0, 6, 2], b: [0, 2, 6, 4] });
});

test("rows that become empty are closed", () => {
  is(compact(board({ a: [0, 3, 4, 2], b: [0, 9, 4, 1], c: [4, 1, 4, 1] })), {
    a: [0, 0, 4, 2],
    b: [0, 2, 4, 1],
    c: [4, 0, 4, 1],
  });
  is(move(board({ a: [0, 0, 4, 2], b: [0, 2, 4, 1] }), "a", 8, 0), { a: [8, 0, 4, 2], b: [0, 0, 4, 1] });
});

test("a widget never leaves the twelve columns", () => {
  const widgets = board({ a: [8, 0, 4, 2] });
  is(move(widgets, "a", 11, 0), { a: [8, 0, 4, 2] });
  is(move(widgets, "a", -3, -3), { a: [0, 0, 4, 2] });
  is(resize(widgets, "a", 9, 2), { a: [8, 0, 4, 2] });
});

test("a widget is never smaller than its minimum, nor taller than twelve rows", () => {
  const widgets: TGridWidget[] = [{ id: "a", x: 0, y: 0, w: 6, h: 4, min: { w: 3, h: 2 } }];
  assert.deepEqual(resize(widgets, "a", 1, 1)[0], { ...widgets[0], w: 3, h: 2 });
  assert.equal(resize(widgets, "a", 6, 40)[0].h, 12);
  is(resize(board({ a: [0, 0, 6, 4] }), "a", 0, 0), { a: [0, 0, 1, 1] });
});

test("a resized widget stays where it is, also when it reaches one that begins higher up", () => {
  const widgets = board({ a: [0, 0, 6, 2], b: [0, 2, 6, 2], c: [6, 0, 6, 4] });
  is(resize(widgets, "b", 8, 2), { a: [0, 0, 6, 2], b: [0, 2, 8, 2], c: [6, 4, 6, 4] });
});

test("a new widget gets the first gap", () => {
  const widgets = board({ a: [0, 0, 6, 2], b: [9, 0, 3, 2], c: [0, 2, 12, 1] });
  assert.deepEqual(place(widgets, 3, 2), { x: 6, y: 0, w: 3, h: 2 });
  assert.deepEqual(place(widgets, 4, 2), { x: 0, y: 3, w: 4, h: 2 });
  assert.deepEqual(place([], 20, 2), { x: 0, y: 0, w: 12, h: 2 });
});

test("one column keeps the reading order and the heights", () => {
  const widgets = board({ a: [6, 0, 6, 3], b: [0, 3, 12, 1], c: [0, 0, 6, 2] });
  const column = toColumn(widgets);
  assert.deepEqual(
    column.map(({ id }) => id),
    ["c", "a", "b"]
  );
  is(column, { c: [0, 0, 12, 2], a: [0, 2, 12, 3], b: [0, 5, 12, 1] });
});

test("a step goes past the widget in the way, and is refused where there is no room", () => {
  const widgets = board({ a: [0, 0, 6, 2], b: [0, 2, 6, 4] });
  const down = step(widgets, "a", "down");
  assert.ok(down);
  is(down, { a: [0, 4, 6, 2], b: [0, 0, 6, 4] });
  assert.equal(step(down, "a", "down"), null);
  assert.ok(sameCells(step(down, "a", "up") ?? [], widgets));
  assert.equal(step(widgets, "a", "up"), null);
  assert.equal(step(widgets, "a", "start"), null);
  is(step(widgets, "b", "end") ?? [], { a: [0, 0, 6, 2], b: [1, 2, 6, 4] });
  assert.equal(step(board({ a: [0, 0, 12, 12] }), "a", "wider"), null);
  assert.equal(step(board({ a: [0, 0, 12, 12] }), "a", "taller"), null);
});

test("on 200 boards nothing overlaps, no gap stays, and what is put back changes nothing", () => {
  const roll = dice(428);
  for (let i = 0; i < 200; i++) {
    const widgets = anyBoard(roll, 2 + roll(14));
    isTidy(widgets);
    const { id, x, y, w, h } = widgets[roll(widgets.length)];
    isTidy(move(widgets, id, roll(120) / 10, roll(300) / 10));
    const resized = resize(widgets, id, 1 + roll(14), 1 + roll(14));
    isTidy(resized);
    assert.equal(resized.find((widget) => widget.id === id)?.x, x);
    assert.ok(sameCells(move(widgets, id, x, y), widgets));
    assert.ok(sameCells(resize(widgets, id, w, h), widgets));
  }
});

test("30 widgets take less than 2 ms", () => {
  const widgets = anyBoard(dice(30), 30);
  for (let i = 0; i < 200; i++) move(widgets, `${i % 30}`, i % 12, i % 40);
  const start = performance.now();
  for (let i = 0; i < 100; i++) {
    move(widgets, `${i % 30}`, i % 12, i % 40);
    resize(widgets, `${i % 30}`, i % 12, i % 6);
  }
  const each = (performance.now() - start) / 200;
  assert.ok(each < 2, `${each} ms`);
});
