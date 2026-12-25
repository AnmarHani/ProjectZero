// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { dashboardSections, mergeMoves } from "./sections";
import type { TCard } from "./types";

const layout = { x: 0, y: 0, w: 4, h: 2 };
function widget(id: string): TCard {
  return { id, title: id, kind: "text", version: 1, layout, spec: { text: id } };
}
function group(id: string, y: number, ...members: string[]): TCard {
  return { ...widget(id), layout: { ...layout, y }, kind: "group", spec: { members } };
}

test("sections retain layout and ignore deleted, nested and repeated members", () => {
  const a = widget("a"),
    b = widget("b"),
    c = widget("c");
  const first = group("first", 1, "a", "missing", "second"),
    second = group("second", 2, "a", "b");
  assert.deepEqual(dashboardSections([second, a, first, b, c]), {
    ungrouped: [c],
    sections: [
      { group: first, widgets: [a] },
      { group: second, widgets: [b] },
    ],
  });
  assert.deepEqual(dashboardSections([a, b, c]).ungrouped, [a, b, c]);
});
test("empty sections remain available for editing", () => {
  const empty = group("empty", 0);
  assert.deepEqual(dashboardSections([empty]), { ungrouped: [], sections: [{ group: empty, widgets: [] }] });
});
test("moves in different sections are saved together with the latest dimensions", () => {
  const a = { card: "a", ...layout },
    b = { card: "b", ...layout };
  const moved = { ...a, w: 8 };
  assert.deepEqual(mergeMoves(mergeMoves(null, [a]), [b, moved]), [moved, b]);
});
