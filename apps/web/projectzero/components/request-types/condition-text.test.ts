// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TConditionProperty, TConditionTree } from "@/projectzero/components/condition-builder/types";
import TEXTS from "@/projectzero/i18n/en/conditions.json";
import { conditionText } from "./condition-text";

const PROPERTIES: TConditionProperty[] = [
  { key: "price", label: "Estimated price", kind: "money", currency: "USD" },
  { key: "kind", label: "Kind", kind: "option", options: ["Laptop", "Phone"].map((label) => ({ id: label, label })) },
  { key: "extras", label: "Extras", kind: "options", options: [{ id: "bag", label: "Bag" }] },
  { key: "day", label: "First day", kind: "date" },
  { key: "ticked", label: "Is it urgent", kind: "checkbox" },
  { key: "name", label: "City", kind: "text" },
  { key: "@department", label: "Department of the requester", kind: "option", options: [] },
];

const t = (key: string, values: Record<string, unknown> = {}) => {
  const [group, name] = key.replace("pz-conditions:", "").split(".");
  const text = (TEXTS as unknown as Record<string, string & Record<string, string>>)[group];
  const pattern = name ? text[name] : text;
  if (group === "span") return `${values.count as number} ${name}`;
  return pattern.replace(/\{(\w+)\}/g, (_, one: string) => String(values[one]));
};
const said = (tree: TConditionTree) =>
  conditionText(tree, PROPERTIES, { t, locale: "en" }).replace(/[\u2068\u2069]/g, "");

test("each condition is a sentence, and so is its opposite", () => {
  const cases: [TConditionTree, string, string][] = [
    [{ price__gt: "1500" }, "Estimated price is above $1,500.00", "Estimated price is not above $1,500.00"],
    [{ price__gte: "1500" }, "Estimated price is at least $1,500.00", "Estimated price is below $1,500.00"],
    [
      { price__range: "5,10" },
      "Estimated price is between $5.00 and $10.00",
      "Estimated price is not between $5.00 and $10.00",
    ],
    [{ kind__in: "Laptop,Phone" }, "Kind is Laptop or Phone", "Kind is not Laptop or Phone"],
    [{ kind__in: "gone" }, "Kind is an unknown value", "Kind is not an unknown value"],
    [{ extras__in: "bag" }, "Extras includes Bag", "Extras does not include Bag"],
    [{ day__gte: "2026-03-21" }, "First day is after Mar 20, 2026", "First day is not after Mar 20, 2026"],
    [{ day__relative: "past:7:d" }, "First day is in the last 7 d", "First day is not in the last 7 d"],
    [{ day__relative: "today" }, "First day is today", "First day is not today"],
    [{ ticked__exact: true }, "“Is it urgent” is ticked", "“Is it urgent” is not ticked"],
    [{ ticked__exact: false }, "“Is it urgent” is not ticked", "“Is it urgent” is ticked"],
    [{ name__icontains: "Riyadh" }, "City contains “Riyadh”", "City does not contain “Riyadh”"],
    [{ price__isnull: true }, "Estimated price has no answer", "Estimated price has an answer"],
    [{ "@department__isnull": false }, "Department of the requester is set", "Department of the requester is not set"],
  ];
  for (const [tree, yes, no] of cases) {
    assert.equal(said(tree), yes);
    assert.equal(said({ not: tree }), no);
  }
});

test("several conditions are one sentence", () => {
  const price = { price__gt: "1500" };
  const either: TConditionTree = { or: [{ kind__in: "Laptop" }, { ticked__exact: true }] };
  assert.equal(
    said({ and: [price, either] }),
    "Estimated price is above $1,500.00 and (Kind is Laptop or “Is it urgent” is ticked)"
  );
  assert.equal(
    said({ not: { and: [price, either] } }),
    "Estimated price is not above $1,500.00 or (Kind is not Laptop and “Is it urgent” is not ticked)"
  );
  assert.equal(said({ and: [{ gone__gt: "1" }] }), "a question that is gone");
});
