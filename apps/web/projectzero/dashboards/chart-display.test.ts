// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { barScale, displayFor, looksLikeList, segmentShares } from "./chart-display";
import { changeKind, emptySpec, problems, serializeSpec, SOURCES } from "./editor/spec";
import type { TCardSpec } from "./types";

test("saved styles survive loading and saving for either source without changing the calculation", () => {
  for (const source of SOURCES) {
    for (const [kind, display] of [
      ["bar", "ranked"],
      ["pie", "battery"],
      ["pie", "pie"],
    ] as const) {
      // The default of ratings is an average, which has no parts.
      if (display === "battery" && source === "request_ratings") continue;
      const initial = { ...emptySpec(kind, source), filters: { priority__in: "high,urgent" } };
      const style = { ...initial, display };
      assert.deepEqual(serializeSpec(kind, changeKind(style, kind)), style);
      assert.deepEqual(problems(kind, style), []);
      assert.deepEqual(serializeSpec(kind, initial), initial);
      const switched = changeKind(style, kind === "bar" ? "pie" : "bar");
      assert.equal(switched.display, undefined);
      assert.deepEqual(switched.group_by, style.group_by);
      assert.deepEqual(switched.filters, style.filters);
      assert.equal("display" in serializeSpec("number", style), false);
    }
  }
});

test("segments require counts or sums and reject incompatible type changes", () => {
  const spec: TCardSpec = { ...emptySpec("pie"), display: "battery" };
  assert.equal(displayFor("pie", spec), "battery");
  spec.measures = [{ fn: "sum", key: "age_days" }];
  assert.equal(displayFor("pie", spec), "battery");
  spec.measures = [{ fn: "avg", key: "age_days" }];
  assert.equal(displayFor("pie", spec), undefined);
  assert.ok(problems("pie", spec).some(({ path }) => path === "spec.display"));
  assert.equal(displayFor("pie", { ...spec, display: "pie" }), "pie");
  assert.equal(displayFor("bar", spec), undefined);
  assert.equal(displayFor("pie", { ...spec, display: "ranked" }), undefined);
});

test("segment widths use raw shares and displayed percentages total 100 after rounding", () => {
  const equal = segmentShares([1, 1, 1, 0]);
  assert.deepEqual(
    equal?.map((value) => value.rounded),
    [0.334, 0.333, 0.333, 0]
  );
  assert.equal(equal?.[0].ratio, 1 / 3);
  assert.deepEqual(
    segmentShares([0.1, 0.2, 0.7])?.map((value) => value.rounded),
    [0.1, 0.2, 0.7]
  );
  assert.equal(segmentShares([100, 0])?.[1].ratio, 0);
  assert.equal(segmentShares(Array.from({ length: 12 }, () => 1))?.length, 12);
});

test("percentages stay unavailable for missing, all-zero and negative data", () => {
  for (const values of [[], [0, 0], [-1, 10], [null, 1], [NaN, 1], [2, Infinity]])
    assert.equal(segmentShares(values), null);
});

test("bars lie down as soon as a name would have no room below them", () => {
  const points = (names: string[]) =>
    ({ points: names.map((name) => ({ name })) }) as Parameters<typeof looksLikeList>[1];
  const spec = emptySpec("bar");
  const short = points(["High", "Low"]);
  assert.equal(looksLikeList(spec, short, 400), false);
  assert.equal(looksLikeList({ ...spec, display: "ranked" }, short, 400), true);
  assert.equal(looksLikeList(spec, points(["Waiting for approval", "In progress", "Open"]), 300), true);
  assert.equal(looksLikeList(spec, points(["A", "B", "C", "D", "E", "F"]), 900), true);
  const overTime = { ...spec, group_by: { key: "created_at", bucket: "week" as const } };
  assert.equal(looksLikeList(overTime, points(Array.from({ length: 20 }, () => "Dec 7 to 13")), 300), false);
});

test("signed ranked bars distinguish negative, zero and missing data", () => {
  const scale = barScale([-20, 0, 60, null]);
  assert.deepEqual(scale(-20), { start: 0, width: 0.25, zero: 0.25 });
  assert.deepEqual(scale(0), { start: 0.25, width: 0, zero: 0.25 });
  assert.deepEqual(scale(60), { start: 0.25, width: 0.75, zero: 0.25 });
  assert.equal(scale(null), null);
  assert.equal(barScale([])(null), null);
  assert.equal(barScale([0])(0)?.width, 0);
  assert.equal(barScale([-2, -1])(-1)?.start, 0.5);
});
