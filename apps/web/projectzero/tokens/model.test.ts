// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TTree } from "@/projectzero/services/place.service";
import { allAreas, endChoices, endDays, endOf, filtered, hasAll, placeChoices, usualEnd, withLevel } from "./model";
import type { TAccountAccess, TArea, TToken } from "./types";

const now = new Date(2026, 11, 24, 10, 30);
const AREAS: TArea[] = [
  { area: "work", name: "Work", about: "", levels: ["read", "write"] },
  { area: "audit", name: "Audit log", about: "", levels: ["read"] },
];

test("nothing beyond the longest lifetime is offered", () => {
  assert.deepEqual(endChoices(null), ["7", "30", "90", "365", "day", "never"]);
  assert.deepEqual(endChoices(60), ["7", "30", "60", "day"]);
  assert.deepEqual(endChoices(5), ["5", "day"]);
  assert.deepEqual([null, 60, 400].map(usualEnd), ["90", "60", "90"]);
});

test("a chosen day ends at the present time of day, so that the last one is still allowed", () => {
  const { min, max } = endDays(30, now);
  assert.deepEqual([min, max], ["2026-12-25", "2027-01-23"]);
  assert.equal(endOf("day", max!, now), endOf("30", "", now));
  assert.equal(endOf("never", "", now), null);
  assert.equal(endOf("day", "", now), undefined);
});

test("an area that can only be read is never given for changes", () => {
  assert.deepEqual(allAreas(AREAS, "write"), { work: "write", audit: "read" });
  assert.equal(hasAll({ work: "write", audit: "read" }, AREAS, "write"), true);
  assert.equal(hasAll({ work: "read", audit: "read" }, AREAS, "write"), false);
  assert.equal(hasAll({ work: "write", audit: "read" }, AREAS, "read"), true);
  assert.deepEqual(withLevel({ work: "write", audit: "read" }, "work", undefined), { audit: "read" });
});

const project = (id: string) => ({ kind: "project" as const, id, label: id, can: [] });
const tree: TTree = {
  can: [],
  departments: [
    {
      id: "it",
      code: "IT",
      label: "IT",
      can: [],
      requests: null,
      children: [
        { kind: "folder", id: "f", label: "Old", can: [], children: [project("a")] },
        { kind: "type", id: "t", label: "Laptop", can: [] },
        project("b"),
      ],
    },
  ],
  projects: [project("c")],
};
const role = (kind: string, id: string | null) => ({ place: { kind, id, label: id } }) as TAccountAccess;
const keys = (access?: TAccountAccess[]) => placeChoices(tree, access).map(({ key }) => key);

test("a service account's token is limited only to places in which the account has a role", () => {
  const all = ["department:it", "project:a", "project:b", "project:c"];
  assert.deepEqual(keys(), all);
  assert.deepEqual(keys([role("organization", null)]), all);
  assert.deepEqual(keys([role("department", "it")]), all.slice(0, 3));
  assert.deepEqual(keys([role("folder", "f"), role("project", "c")]), ["project:a", "project:c"]);
  assert.deepEqual(keys([]), []);
});

test("the filters of the list", () => {
  const token = (name: string, more: Partial<TToken>) =>
    ({ name, person: { id: "1", display_name: "Sara" }, state: "live", expires_at: null, ...more }) as TToken;
  const old = "2026-01-01T00:00:00Z";
  const tokens = [
    token("Reports", { made_at: old, last_used_at: now.toISOString() }),
    token("Backup", { made_at: old, last_used_at: null, expires_at: "2027-01-01T00:00:00Z" }),
    token("Shop", { made_at: now.toISOString(), last_used_at: null, service_account: true, state: "paused" }),
  ];
  const names = (filter: object) =>
    filtered(tokens, { query: "", whose: "all", state: "all", ...filter }, now).map(({ name }) => name);
  assert.deepEqual(names({ query: "sara" }), ["Reports", "Backup", "Shop"]);
  assert.deepEqual(names({ query: "rep" }), ["Reports"]);
  assert.deepEqual(names({ whose: "accounts" }), ["Shop"]);
  assert.deepEqual(names({ whose: "people", state: "endless" }), ["Reports"]);
  assert.deepEqual(names({ state: "unused" }), ["Backup"]);
  assert.deepEqual(names({ state: "paused" }), ["Shop"]);
});
