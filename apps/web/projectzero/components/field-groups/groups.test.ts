// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { ALL_ISSUES } from "@plane/constants";
import { emptyGroupOf, fieldGroupKey, fieldGroupsHolding, groupParam, orderedGroups } from "./groups";

describe("fieldGroupsHolding", () => {
  const grouped = { small: ["a", "b"], large: ["c"], None: ["d"] };
  const subGrouped = { s1: { red: ["a"], blue: ["a", "b"] }, s2: { red: ["c"], None: [] } };

  it("keeps an item in the groups that hold it", () => {
    assert.deepEqual(fieldGroupsHolding(grouped, "b", "group"), ["small"]);
    assert.deepEqual(fieldGroupsHolding(subGrouped, "a", "group"), ["s1"]);
  });

  it("finds every sub-group of an item that has many values", () => {
    const found = fieldGroupsHolding(subGrouped, "a", "sub");
    found.sort();
    assert.deepEqual(found, ["blue", "red"]);
  });

  it("puts an item that no group holds in the group of no value", () => {
    assert.deepEqual(fieldGroupsHolding(grouped, "new", "group"), ["None"]);
    assert.deepEqual(fieldGroupsHolding(grouped, "new", "group", "False"), ["False"]);
    assert.deepEqual(fieldGroupsHolding(subGrouped, "new", "sub"), ["None"]);
  });

  it("has no sub-group where the server made none", () => {
    assert.deepEqual(fieldGroupsHolding(grouped, "a", "sub"), []);
  });

  it("does not read the list of all items as a group", () => {
    assert.deepEqual(fieldGroupsHolding({ [ALL_ISSUES]: ["a"] }, "a", "group"), ["None"]);
  });
});

describe("fieldGroupKey", () => {
  it("groups by the list while the server sends the groups", () => {
    assert.equal(fieldGroupKey({ small: ["a"] }, "group"), "id");
    assert.equal(fieldGroupKey({ s1: { red: ["a"] } }, "sub"), "id");
    assert.equal(fieldGroupKey(undefined, "group"), "id");
  });

  it("does not group a list that the server sent without the field", () => {
    assert.equal(fieldGroupKey({ [ALL_ISSUES]: ["a"] }, "group"), undefined);
    assert.equal(fieldGroupKey({ small: ["a"] }, "sub"), undefined);
  });
});

describe("groupParam", () => {
  it("names the field and the group", () => {
    assert.equal(groupParam("customproperty_f1", "2026-12-18"), "customproperty_f1:2026-12-18");
  });

  it("is nothing for Plane's groups and for the list of all items", () => {
    assert.equal(groupParam("state", "s1"), undefined);
    assert.equal(groupParam("customproperty_f1", ALL_ISSUES), undefined);
    assert.equal(groupParam(null, "s1"), undefined);
  });
});

describe("orderedGroups", () => {
  it("orders dates and ratings by value, with no value last", () => {
    assert.deepEqual(orderedGroups(["None", "2026-12-24", "2026-12-18"], "date"), ["2026-12-18", "2026-12-24", "None"]);
    assert.deepEqual(orderedGroups(["10", "None", "2"], "rating"), ["2", "10", "None"]);
  });

  it("orders people by name", () => {
    const names: Record<string, string> = { u1: "Sara", u2: "Huda" };
    assert.deepEqual(
      orderedGroups(["u1", "u2"], "person", (id) => names[id]),
      ["u2", "u1", "None"]
    );
  });
});

describe("emptyGroupOf", () => {
  it("is False for a checkbox, since no value reads as not ticked", () => {
    assert.equal(emptyGroupOf("checkbox"), "False");
    assert.equal(emptyGroupOf("dropdown"), "None");
  });
});
