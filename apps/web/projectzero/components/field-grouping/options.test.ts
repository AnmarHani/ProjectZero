/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TFieldType } from "@/projectzero/fields/types";
import { setVisibleFields } from "@/projectzero/filters/visible-fields";
import { IssueFilterHelperStore } from "@/store/issue/helpers/issue-filter-helper.store";
import {
  affectsDisplay,
  displayFieldKeys,
  fieldOrderedIds,
  groupableFields,
  sortableFields,
  visibleDisplay,
} from "./options";

const grouped = ["dropdown", "labels", "person", "checkbox", "date", "rating"] as const;
const sortable = [...grouped, "datetime", "text", "long_text", "number", "money", "progress", "link"] as const;
const types: TFieldType[] = [...sortable, "file", "relation"];
const fields = new Map(types.map((type) => [`customproperty_${type}`, type]));
const saved = {
  layout: "kanban",
  group_by: "customproperty_dropdown",
  sub_group_by: "customproperty_person",
  order_by: "-customproperty_money",
} as const;

test("the menus match the server's grouping and ordering capabilities", () => {
  const all = types.map((type) => ({ type }));
  assert.deepEqual(
    groupableFields(all).map((f) => f.type),
    grouped
  );
  assert.deepEqual(
    sortableFields(all).map((f) => f.type),
    sortable
  );
});
test("an unavailable group also drops its nested groups without editing the saved view", () => {
  const hidden = { ...saved, group_by: "customproperty_hidden" } as const;
  assert.deepEqual(visibleDisplay(hidden, fields), { ...saved, group_by: null, sub_group_by: null });
  assert.equal(hidden.group_by, "customproperty_hidden");
  assert.equal(visibleDisplay(saved, fields), saved);
});
test("an unavailable or unsupported sub-group and order leave the primary group alone", () => {
  for (const order_by of ["customproperty_file", "-customproperty_private"] as const) {
    assert.deepEqual(visibleDisplay({ ...saved, sub_group_by: "customproperty_money", order_by }, fields), {
      ...saved,
      sub_group_by: null,
      order_by: "-created_at",
    });
  }
  const native = { group_by: "priority", order_by: "sort_order" } as const;
  assert.equal(visibleDisplay(native, undefined), native);
});
test("a changed value affects only active grouping levels or the active sort in either direction", () => {
  for (const id of ["dropdown", "person", "money"]) assert.ok(affectsDisplay(saved, [id]));
  assert.ok(affectsDisplay({ ...saved, order_by: "customproperty_money" }, ["other", "money"]));
  assert.equal(affectsDisplay({ ...saved, layout: "spreadsheet" }, ["dropdown"]), false);
  assert.equal(affectsDisplay(saved, ["other"]), false);
  assert.equal(affectsDisplay(undefined, ["money"]), false);
});

test("a reader's first query and next page can only contain keys offered to that reader in this project", () => {
  class Filters extends IssueFilterHelperStore {
    protected override rootIssueStore = { currentUserId: "member", projectId: "one" };
  }
  const store = new Filters();
  const query = () => store.computedFilteredParams({}, saved, ["group_by", "sub_group_by", "order_by"]);
  const definitions = [
    { id: "dropdown", type: "dropdown" },
    { id: "person", type: "person" },
    { id: "money", type: "money" },
  ] satisfies { id: string; type: TFieldType }[];
  setVisibleFields("manager", "one", definitions);
  setVisibleFields("member", "two", definitions);
  assert.deepEqual(query(), { layout: "kanban", filters: "{}", order_by: "-created_at" });
  setVisibleFields("member", "one", definitions.slice(1));
  assert.deepEqual(query(), { layout: "kanban", filters: "{}", order_by: "-customproperty_money" });
  setVisibleFields("member", "one", definitions);
  assert.deepEqual(query(), { ...saved, filters: "{}" });
  const page = store.getPaginationParams(query(), { perPageCount: 10, canGroup: true }, "10:2:0", "small", "alex");
  assert.equal(page.field_group, "customproperty_dropdown:small");
  assert.equal(page.field_sub_group, "customproperty_person:alex");
  assert.equal(page.order_by, saved.order_by);
  assert.equal(page.group_by, undefined);
  assert.equal(page.sub_group_by, undefined);
});

test("calendar and timeline do not activate a field chosen in the previous layout", () => {
  for (const layout of ["calendar", "gantt_chart"]) {
    const other = { ...saved, layout };
    assert.deepEqual(displayFieldKeys(other), []);
    assert.equal(visibleDisplay(other, fields)?.order_by, "-created_at");
  }
});

test("field ordering preserves the received sequence across pages regardless of creation time", () => {
  const first = [
    { id: "old", created_at: "2022" },
    { id: "new", created_at: "2026" },
  ];
  const next = [
    { id: "other", created_at: "2024" },
    { id: "empty", created_at: "2025" },
  ];
  assert.deepEqual(fieldOrderedIds([...first, ...next], "customproperty_money"), ["old", "new", "other", "empty"]);
  assert.deepEqual(fieldOrderedIds([next[0], ...first, next[1]], "-customproperty_money"), [
    "other",
    "old",
    "new",
    "empty",
  ]);
  assert.equal(fieldOrderedIds(first, "-created_at"), undefined);
});
