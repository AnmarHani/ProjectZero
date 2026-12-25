// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { THealthStatus, TProjectRow } from "@/projectzero/services/projects-overview.service";
import { NO_QUERY, choicesOf, readQuery, shownRows, writeQuery } from "./query";

const row = (name: string, status: THealthStatus | null, more: Partial<TProjectRow> = {}): TProjectRow => ({
  id: name,
  identifier: name.slice(0, 3).toUpperCase(),
  name,
  logo_props: {} as TProjectRow["logo_props"],
  manager: null,
  clients: [],
  done: 0,
  total: 0,
  late: 0,
  starts: null,
  ends: null,
  health: { status, suggested: status, reasons: [], chosen: null },
  money: null,
  can: [],
  ...more,
});
const ROWS = [
  row("Website", "on_track", { done: 1, total: 4, ends: "2027-03-01", manager: { id: "m", name: "Mona" } }),
  row("App", "late", { done: 3, total: 4, ends: "2027-01-01", clients: [{ id: "n", name: "Northwind" }] }),
  row("Shop", null),
  row("Brand", "at_risk", { done: 4, total: 4, manager: { id: "a", name: "Adam" } }),
];
const names = (query: Partial<typeof NO_QUERY>) =>
  shownRows(ROWS, { ...NO_QUERY, ...query }, "en").map(({ name }) => name);

test("what needs somebody most comes first", () => {
  assert.deepEqual(names({}), ["App", "Brand", "Website", "Shop"]);
  assert.deepEqual(names({ isReversed: true }), ["Shop", "Website", "Brand", "App"]);
});

test("a project without the value stands last both ways", () => {
  assert.deepEqual(names({ sort: "ends" }), ["App", "Website", "Brand", "Shop"]);
  assert.deepEqual(names({ sort: "ends", isReversed: true }), ["Website", "App", "Brand", "Shop"]);
  assert.deepEqual(names({ sort: "progress", isReversed: true }), ["Brand", "App", "Website", "Shop"]);
});

test("filters narrow each other", () => {
  assert.deepEqual(names({ words: " sho " }), ["Shop"]);
  assert.deepEqual(names({ health: ["late", "on_track"] }), ["App", "Website"]);
  assert.deepEqual(names({ client: "n" }), ["App"]);
  assert.deepEqual(names({ client: "n", manager: "m" }), []);
  assert.deepEqual(
    choicesOf(ROWS, "manager", "en").map(({ name }) => name),
    ["Adam", "Mona"]
  );
});

test("the address holds only what was chosen, and is read back", () => {
  assert.equal(writeQuery(NO_QUERY), "");
  const query = { ...NO_QUERY, words: "a b", health: ["none" as const, "late" as const], sort: "ends" as const };
  assert.equal(writeQuery(query), "q=a+b&health=late%2Cnone&sort=ends");
  assert.deepEqual(readQuery(new URLSearchParams(writeQuery(query))), { ...query, health: ["late", "none"] });
  assert.deepEqual(readQuery(new URLSearchParams("sort=-x&health=y")), { ...NO_QUERY, isReversed: true });
});
