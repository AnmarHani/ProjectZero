// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { dashboardListHref, directorySections, librarySections, listParams } from "./places";
import type { TDashboardRow } from "./types";

test("central lists and breadcrumbs never lead to project dashboard tabs", () => {
  assert.deepEqual(listParams("all"), { tab: "all" });
  assert.deepEqual(listParams("ready-made"), { tab: "ready_made" });
  const shared = { project: null, ready_made: null, is_mine: false };
  assert.equal(dashboardListHref("org", shared), "/org/dashboards/?tab=shared");
  assert.equal(dashboardListHref("org", { ...shared, is_mine: true }), "/org/dashboards/?tab=mine");
  assert.equal(dashboardListHref("org", { ...shared, ready_made: "my-work" }), "/org/dashboards/?tab=ready-made");
  assert.equal(dashboardListHref("org", { ...shared, project: { id: "id", label: "Sales" } }), "/org/dashboards/");
});

test("one dashboard appears once in each project without duplicating or changing the report", () => {
  const a = { id: "1", label: "Design" },
    b = { id: "2", label: "Support" };
  const both = { id: "one", source_projects: [b, a, a] } as TDashboardRow;
  const none = { id: "none", source_projects: [] } as unknown as TDashboardRow;
  const rows = [both, none];
  assert.deepEqual(directorySections(rows, null, false, "en")[0].rows, rows);
  const grouped = directorySections(rows, null, true, "en");
  assert.deepEqual(
    grouped.map((s) => s.id),
    ["1", "2", "none"]
  );
  assert.equal(grouped[0].rows[0], grouped[1].rows[0]);
  assert.deepEqual(directorySections(rows, "2", true, "en")[0].rows, [both]);
  assert.deepEqual(directorySections(rows, "3", true, "en"), []);
});

test("each dashboard stands once in the library, a pinned one on top", () => {
  const row = (id: string, more: Partial<TDashboardRow>) => ({ id, is_pinned: false, ...more }) as TDashboardRow;
  const own = [
    row("mine", { is_mine: true }),
    row("kept", { is_mine: true, is_pinned: true }),
    row("shared", { is_mine: false }),
    row("report", { is_mine: false, project: { id: "1", label: "Move" } }),
  ];
  const ready = [row("week", { ready_made: "my-work", is_pinned: true }), row("late", { ready_made: "deadlines" })];
  const ids = (tab: Parameters<typeof librarySections>[2], project: string | null = null) =>
    librarySections(own, ready, tab, project).map(({ id, rows }) => [id, rows.map((each) => each.id)]);
  assert.deepEqual(ids("all"), [
    ["pinned", ["kept", "week"]],
    ["mine", ["mine"]],
    ["shared", ["shared", "report"]],
    ["ready_made", ["late"]],
  ]);
  assert.deepEqual(ids("mine"), [["mine", ["mine", "kept"]]]);
  assert.deepEqual(ids("ready-made"), [["ready_made", ["week", "late"]]]);
  assert.deepEqual(ids("all", "1"), [["shared", ["report"]]]);
  assert.deepEqual(ids("all", "2"), []);
});
