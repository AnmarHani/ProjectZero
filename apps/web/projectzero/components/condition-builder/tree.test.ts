// SPDX-License-Identifier: AGPL-3.0-only

// From apps/web: ../../packages/i18n/node_modules/.bin/tsx --test projectzero/components/condition-builder/tree.test.ts

import assert from "node:assert/strict";
import { test } from "node:test";
import { buildCondition, operatorsFor, parseCondition, shiftIsoDate } from "./operators";
import {
  add,
  childrenOf,
  count,
  depth,
  groupKeyOf,
  isSimple,
  normalize,
  notChildOf,
  remove,
  replace,
  toggleGroup,
  unavailableKeys,
  withoutKeys,
  wrapInGroup,
} from "./tree";
import type { TConditionProperty, TConditionTree } from "./types";

const A: TConditionTree = { state_id__exact: "open" };
const B: TConditionTree = { priority__in: "urgent,high" };
const C: TConditionTree = { assignee_id__in: "@me" };
const D: TConditionTree = { customproperty_cost__gt: "100" };
const E: TConditionTree = { customproperty_secret__exact: "yes" };

function evaluateNode(tree: TConditionTree, row: Record<string, string | boolean>): boolean | null {
  const groupOp = groupKeyOf(tree);
  if (groupOp) {
    const parts = childrenOf(tree)
      .map((child) => evaluateNode(child, row))
      .filter((part): part is boolean => part !== null);
    if (parts.length === 0) return null;
    return groupOp === "and" ? parts.every(Boolean) : parts.some(Boolean);
  }
  const inner = notChildOf(tree);
  if (inner) {
    const result = evaluateNode(inner, row);
    return result === null ? null : !result;
  }
  const entries = Object.entries(tree);
  if (entries.length === 0) return null;
  return entries.every(([key, value]) => {
    const [prop, lookup = "exact"] = key.split("__");
    const cell = row[prop];
    if (lookup === "exact") return cell === value;
    if (lookup === "in" && typeof value === "string") return value.split(",").includes(String(cell));
    if (lookup === "gt") return Number(cell) > Number(value);
    return false;
  });
}

function evaluate(tree: TConditionTree, row: Record<string, string | boolean>): boolean {
  return evaluateNode(tree, row) ?? true;
}

test("isSimple recognizes flat trees and rejects complex structures", () => {
  assert.equal(isSimple({}), true);
  assert.equal(isSimple({ state_id__exact: "open" }), true);
  assert.equal(isSimple({ and: [{ state_id__exact: "open" }, { priority__in: "high,urgent" }] }), true);
  assert.equal(isSimple({ and: [{ target_date__range: "2026-01-01,2026-01-31" }] }), true);

  assert.equal(isSimple({ or: [A, B] }), false);
  assert.equal(isSimple({ and: [A, { or: [B, C] }] }), false);
  assert.equal(isSimple({ and: [{ and: [A] }] }), false);
  assert.equal(isSimple({ not: A }), false);
  assert.equal(isSimple({ customproperty_cost__gte: "10" }), false);
  assert.equal(isSimple({ customproperty_title__icontains: "lamp" }), false);
  assert.equal(isSimple({ customproperty_cost__isnull: true }), false);
  assert.equal(isSimple({ target_date__relative: "next:7:d" }), false);
  assert.equal(isSimple({ assignee_id__in: "@me" }), false);
  assert.equal(isSimple({ and: [{ assignee_id__in: "u1,@my_department" }] }), false);
  assert.equal(isSimple({ AND: [A] } as unknown as TConditionTree), false);
  assert.equal(isSimple({ state_id__exact: "open", priority__exact: "high" }), false);
  assert.equal(isSimple({ customproperty_cb__exact: true }), true);
});

test("count and depth measure nested groups accurately", () => {
  assert.equal(count({}), 0);
  assert.equal(depth({}), 0);
  assert.equal(count(A), 1);
  assert.equal(depth(A), 0);
  assert.equal(count({ not: A }), 1);
  assert.equal(depth({ not: A }), 0);

  const level2: TConditionTree = { and: [A, { or: [B, C] }] };
  assert.equal(count(level2), 3);
  assert.equal(depth(level2), 2);

  const level3: TConditionTree = { and: [A, { or: [B, { and: [C, D] }] }] };
  assert.equal(count(level3), 4);
  assert.equal(depth(level3), 3);
});

test("edits by path work at depth 1, 2, and 3 and do not mutate inputs", () => {
  const start: TConditionTree = { and: [A] };
  const added1 = add(start, [], B);
  assert.deepEqual(start, { and: [A] });
  assert.deepEqual(added1, { and: [A, B] });

  const withGroup2 = add(added1, [], { or: [C] });
  assert.deepEqual(withGroup2, { and: [A, B, { or: [C] }] });
  assert.equal(depth(withGroup2), 2);

  const added2 = add(withGroup2, [2], D);
  assert.deepEqual(added2, { and: [A, B, { or: [C, D] }] });

  const withGroup3 = add(added2, [2], { and: [E] });
  assert.deepEqual(withGroup3, { and: [A, B, { or: [C, D, { and: [E] }] }] });
  assert.equal(depth(withGroup3), 3);

  const added3 = add(withGroup3, [2, 2], A);
  assert.deepEqual(added3, { and: [A, B, { or: [C, D, { and: [E, A] }] }] });

  const replaced3 = replace(added3, [2, 2, 1], B);
  assert.deepEqual(replaced3, { and: [A, B, { or: [C, D, { and: [E, B] }] }] });

  const toggled3 = toggleGroup(replaced3, [2, 2]);
  assert.deepEqual(toggled3, { and: [A, B, { or: [C, D, { or: [E, B] }] }] });

  const removedLast = remove(toggled3, [2, 2, 1]);
  assert.deepEqual(removedLast, { and: [A, B, { or: [C, D, { or: [E] }] }] });

  const removedEmptyGroup = remove(removedLast, [2, 2, 0]);
  assert.deepEqual(removedEmptyGroup, { and: [A, B, { or: [C, D] }] });

  const wrapped = wrapInGroup({ and: [A, B] }, [0], "or");
  assert.deepEqual(wrapped, { and: [{ or: [A] }, B] });
  assert.equal(depth(wrapped), 2);
});

test("a fourth nesting level cannot be added or wrapped", () => {
  const level3: TConditionTree = { and: [{ or: [{ and: [A] }] }] };
  assert.equal(depth(level3), 3);

  const attemptAdd = add(level3, [0, 0], { or: [B] });
  assert.deepEqual(attemptAdd, level3);

  const attemptWrap = wrapInGroup(level3, [0, 0, 0], "or");
  assert.deepEqual(attemptWrap, level3);

  const attemptLeafAtLevel3 = add(level3, [0, 0], B);
  assert.deepEqual(attemptLeafAtLevel3, { and: [{ or: [{ and: [A, B] }] }] });
});

test("unavailableKeys and withoutKeys drop unseen keys and collapse empty groups", () => {
  const properties: TConditionProperty[] = [
    { key: "state_id", label: "State", kind: "option" },
    { key: "priority", label: "Priority", kind: "option" },
    { key: "customproperty_cost", label: "Cost", kind: "number" },
  ];
  const tree: TConditionTree = {
    and: [
      A,
      { or: [E, { not: { customproperty_secret__icontains: "x" } }] },
      { or: [B, { customproperty_other__exact: "1" }] },
    ],
  };

  assert.deepEqual(unavailableKeys(tree, properties), ["customproperty_secret", "customproperty_other"]);
  assert.deepEqual(withoutKeys(tree, ["customproperty_secret", "customproperty_other"]), {
    and: [A, B],
  });

  const allHidden: TConditionTree = { or: [E, { not: E }] };
  assert.deepEqual(withoutKeys(allHidden, ["customproperty_secret"]), {});

  const nestedOrInAnd: TConditionTree = { and: [A, { or: [E] }] };
  assert.deepEqual(withoutKeys(nestedOrInAnd, ["customproperty_secret"]), A);
});

test("normalize collapses single-child groups and preserves meaning over sample rows", () => {
  const rows: Record<string, string | boolean>[] = [
    { state_id: "open", priority: "urgent", customproperty_cost: "150" },
    { state_id: "open", priority: "low", customproperty_cost: "50" },
    { state_id: "done", priority: "high", customproperty_cost: "200" },
    { state_id: "done", priority: "low", customproperty_cost: "10" },
  ];
  const trees: TConditionTree[] = [
    { and: [A] },
    { or: [{ and: [A] }] },
    { and: [{ or: [A, B] }, { and: [{ not: { not: D } }] }] },
    { and: [{ not: A }, { or: [{ and: [] }, B] }] },
    { or: [] },
  ];
  const expected: TConditionTree[] = [A, A, { and: [{ or: [A, B] }, D] }, { and: [{ not: A }, B] }, {}];

  for (let i = 0; i < trees.length; i++) {
    const normalized = normalize(trees[i]);
    assert.deepEqual(normalized, expected[i]);
    for (const row of rows) {
      assert.equal(evaluate(normalized, row), evaluate(trees[i], row));
    }
  }
});

test("buildCondition and parseCondition round-trip operators, relative dates, and tokens", () => {
  const state: TConditionProperty = { key: "state_id", label: "State", kind: "option" };
  const assignee: TConditionProperty = { key: "assignee_id", label: "Assignee", kind: "person" };
  const due: TConditionProperty = { key: "target_date", label: "Due date", kind: "date" };
  const customDate: TConditionProperty = { key: "customproperty_d1", label: "Review date", kind: "datetime" };
  const cost: TConditionProperty = { key: "customproperty_c1", label: "Cost", kind: "money", currency: "USD" };
  const title: TConditionProperty = { key: "customproperty_t1", label: "Notes", kind: "text" };
  const flag: TConditionProperty = { key: "customproperty_f1", label: "Approved", kind: "checkbox" };

  assert.deepEqual(buildCondition(state, "is_any_of", ["s1"]), { state_id__exact: "s1" });
  assert.deepEqual(buildCondition(state, "is_any_of", ["s1", "s2"]), { state_id__in: "s1,s2" });
  assert.deepEqual(buildCondition(state, "is_none_of", ["s1"]), { not: { state_id__in: "s1" } });

  assert.deepEqual(buildCondition(assignee, "is_any_of", ["@me"]), { assignee_id__in: "@me" });
  assert.deepEqual(buildCondition(assignee, "is_any_of", ["@me", "@my_department"]), {
    assignee_id__in: "@me,@my_department",
  });
  assert.deepEqual(parseCondition({ assignee_id__in: "@me,@my_department" }), {
    propertyKey: "assignee_id",
    operatorId: "is_any_of",
    value: ["@me", "@my_department"],
  });

  assert.equal(shiftIsoDate("2026-12-01", -1), "2026-11-30");
  assert.equal(shiftIsoDate("2024-02-28", 1), "2024-02-29");

  assert.deepEqual(buildCondition(due, "rel_next", { count: 7, unit: "d" }), { target_date__relative: "next:7:d" });
  assert.deepEqual(parseCondition({ target_date__relative: "next:7:d" }), {
    propertyKey: "target_date",
    operatorId: "rel_next",
    value: { count: 7, unit: "d" },
  });
  assert.deepEqual(buildCondition(due, "rel_this_quarter", null), { target_date__relative: "this:q" });
  assert.deepEqual(buildCondition(due, "is_before", "2026-12-20"), {
    target_date__range: "1900-01-01,2026-12-19",
  });
  assert.deepEqual(parseCondition({ target_date__range: "1900-01-01,2026-12-19" }), {
    propertyKey: "target_date",
    operatorId: "is_before",
    value: "2026-12-20",
  });

  assert.deepEqual(buildCondition(customDate, "is_after", "2026-12-20"), {
    customproperty_d1__gte: "2026-12-21",
  });
  assert.deepEqual(parseCondition({ customproperty_d1__gte: "2026-12-21" }), {
    propertyKey: "customproperty_d1",
    operatorId: "is_after",
    value: "2026-12-20",
  });
  assert.deepEqual(buildCondition(customDate, "is_empty", null), { customproperty_d1__isnull: true });
  assert.deepEqual(buildCondition(customDate, "is_not_empty", null), { customproperty_d1__isnull: false });

  assert.deepEqual(buildCondition(cost, "gte", "250.50"), { customproperty_c1__gte: "250.50" });
  assert.deepEqual(buildCondition(cost, "between", ["10", "50"]), { customproperty_c1__range: "10,50" });
  assert.equal(buildCondition(cost, "gt", ""), null);

  assert.deepEqual(buildCondition(title, "does_not_contain", "urgent"), {
    not: { customproperty_t1__icontains: "urgent" },
  });
  assert.deepEqual(parseCondition({ not: { customproperty_t1__icontains: "urgent" } }), {
    propertyKey: "customproperty_t1",
    operatorId: "does_not_contain",
    value: "urgent",
  });
  assert.deepEqual(buildCondition(flag, "is", true), { customproperty_f1__exact: true });
  assert.deepEqual(parseCondition({ customproperty_f1__exact: false }), {
    propertyKey: "customproperty_f1",
    operatorId: "is",
    value: false,
  });

  // Built-ins never offer is_empty/is_not_empty because IssueFilterSet rejects __isnull.
  assert.equal(
    operatorsFor(state).some((op) => op.id === "is_empty"),
    false
  );
  assert.equal(
    operatorsFor(assignee).some((op) => op.id === "is_empty"),
    false
  );
  assert.equal(
    operatorsFor(due).some((op) => op.id === "is_empty"),
    false
  );
  assert.equal(
    operatorsFor(customDate).some((op) => op.id === "is_empty"),
    true
  );
  assert.deepEqual(buildCondition(due, "rel_last", { count: 2, unit: "w" }), {
    target_date__relative: "past:2:w",
  });
  assert.equal(remove(A, []).constructor, Object);
  assert.deepEqual(remove(A, []), {});
  assert.deepEqual(withoutKeys(A, new Set(["missing"])), A);
});
