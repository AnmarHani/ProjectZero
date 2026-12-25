// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPayload } from "../../services/template.service";
import { emptyDraft, itemsOf, problemsBy } from "../draft";
import {
  addPart,
  changeLabel,
  changeState,
  editProject,
  limits,
  moveRow,
  partsWithout,
  references,
  rowKey,
  tabForProblem,
  viewFilters,
  withoutState,
} from "./draft";

const source: TPayload = {
  ...emptyDraft("project"),
  cycles: [
    { n: 7, name: "First", start: "START", end: "{{cycle7.start}} + 6 days" },
    { n: 11, name: "Next" },
  ],
  modules: [{ n: 11, name: "Review", due: "{{cycle7.end}}" }],
  project: {
    name: "Release",
    features: { time_tracking: true },
    states: [
      { name: "To do", group: "unstarted", default: true },
      { name: "Working", group: "started" },
    ],
    labels: [{ name: "Scope", name_ar: "النطاق" }],
    fields: [{ id: "kept" }],
  },
  items: [
    {
      n: 1,
      title: "Review",
      state: { name: "Working" },
      labels: [{ name: "Scope" }, { var: "priority" }],
      modules: [11],
      cycle: 11,
    },
  ],
};

test("reordering and extending cycles preserve both independent numbering systems and settings", () => {
  const cycles = source.cycles!;
  const reordered = moveRow(cycles, 1, -1);
  assert.equal(moveRow(reordered, 0, -1), reordered);
  assert.equal(moveRow(reordered, 1, 1), reordered);
  const next = addPart({ ...source, cycles: reordered }, "cycles");
  assert.deepEqual(
    next.cycles?.map((row) => row.n),
    [11, 7, 12]
  );
  assert.equal(itemsOf(next)[0].cycle, 11);
  assert.deepEqual(itemsOf(next)[0].modules, [11]);
  assert.deepEqual(next.project?.features, { time_tracking: true, cycles: true });
  assert.deepEqual(editProject(next, { kind: "list" }).cycles, next.cycles);
  assert.deepEqual(next.project?.fields, source.project?.fields);
  assert.deepEqual(source.project?.features, { time_tracking: true });
  const full = {
    ...source,
    modules: Array.from({ length: limits.modules }, (_, i) => ({ n: i + 1, name: String(i) })),
  };
  assert.equal(addPart(full, "modules"), full);
});

test("a cycle referenced only by a module rule cannot disappear, nor can a work item's module", () => {
  const used = references(source);
  assert.deepEqual(used.cycles, new Set([7, 11]));
  assert.equal(partsWithout(source, "cycles", 7), source);
  assert.equal(partsWithout(source, "modules", 11), source);
  const cleared = partsWithout({ ...source, items: [] }, "modules", 11);
  assert.deepEqual(cleared.modules, []);
  assert.deepEqual(partsWithout(cleared, "cycles", 7).cycles, [{ n: 11, name: "Next" }]);
  const other = { ...cleared, cycles: [...source.cycles!, { n: 12, name: "Ship {{ cycle7.end }}" }] };
  assert(references(other).cycles.has(7));
  assert(!references(other).cycles.has(11));
});

test("editing a state propagates its references, keeps one default and preserves the row identity", () => {
  const original = source.project!.states!;
  const next = changeState(source, 1, { name: "Active", group: "blocked", default: true });
  const states = next.project!.states!;
  assert.equal(rowKey(states[1]), rowKey(original[1]));
  assert.deepEqual(
    states.map((row) => row.default),
    [false, true]
  );
  assert.deepEqual(itemsOf(next)[0].state, { name: "Active", group: "blocked" });
  assert.equal(withoutState(states, 1)[0].default, true);
  assert.equal(changeState(source, 3, { default: true }), source);
  assert.deepEqual(itemsOf(source)[0].state, { name: "Working" });
});

test("label rename keeps the second language, other labels, and captured fields", () => {
  const changed = changeLabel(source, 0, { name: "Launch", color: "#FED123" });
  assert.equal(rowKey(changed.project!.labels![0]), rowKey(source.project!.labels![0]));
  assert.deepEqual(itemsOf(changed)[0].labels, [{ name: "Launch", color: "#FED123" }, { var: "priority" }]);
  assert.equal(changed.project?.labels?.[0].name_ar, "النطاق");
  assert.deepEqual(changed.project?.fields, source.project?.fields);
  assert.equal(changeLabel(source, 1, { name: "Gone" }), source);
  assert.equal(JSON.stringify(changed).includes("rowKey"), false);
});

test("captured filters can be read without changing saved display preferences", () => {
  assert.deepEqual(
    viewFilters({
      name: "Open",
      filters: { priority: ["urgent", "high"], state: null },
      rich_filters: { and: [{ priority: ["high"] }] },
      display_filters: { group_by: "state" },
    }),
    ["priority · urgent", "priority · high"]
  );
  assert.deepEqual(viewFilters({ name: "All" }), []);
  const localized = viewFilters(
    { name: "Open", filters: { priority: ["urgent", "other"], state_group: ["started"] } },
    (key) => key
  );
  assert.deepEqual(localized, [
    "priority · pz-filters:priority.urgent",
    "priority · other",
    "pz-templates:editor.properties.group · pz-filters:state_group.started",
  ]);
});

test("publication errors go to the appropriate project tab; work item errors keep their item number", () => {
  const problems = ["project.name", "project.states.0.group", "modules.0.due", "cycles.0.start", "items.0.title"].map(
    (at) => ({ at, code: "bad", message: "Check" })
  );
  const found = problemsBy(source, problems);
  assert.deepEqual(
    found.project.map((error) => tabForProblem(error.at)),
    ["settings", "states", "modules", "cycles"]
  );
  assert.deepEqual(found.items.get(1), ["Check"]);
  assert.equal(tabForProblem("items.0.title"), undefined);
});
