// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { ALL_ISSUES } from "@plane/constants";
import {
  areSameGroupFamily,
  dueDateBucketOf,
  dueDateGroupKeyOf,
  formatDueDateBucket,
  isDueDateGroupKey,
  isServerGroupKey,
  nestedSubGroupKey,
  nextGroupUpdate,
  orderedDueDateGroups,
} from "./due-date";
import { fieldGroupKey, fieldGroupsHolding, groupParam } from "./groups";

describe("due-date key helpers", () => {
  it("accepts only day, week, month, and year buckets", () => {
    for (const bucket of ["day", "week", "month", "year"] as const) {
      const key = dueDateGroupKeyOf(bucket);
      assert.equal(key, `target_date:${bucket}`);
      assert.equal(isDueDateGroupKey(key), true);
      assert.equal(dueDateBucketOf(key), bucket);
      assert.equal(isServerGroupKey(key), true);
    }

    for (const bad of ["target_date", "target_date:quarter", "target_date:hour", "state", null, undefined]) {
      assert.equal(isDueDateGroupKey(bad), false);
      assert.equal(dueDateBucketOf(bad), undefined);
    }

    assert.equal(isServerGroupKey("customproperty_f1"), true);
    assert.equal(isServerGroupKey("state"), false);
    assert.equal(isServerGroupKey(null), false);
  });

  it("builds field_group / field_sub_group pagination params for due-date buckets", () => {
    assert.equal(groupParam("target_date:month", "2026-12"), "target_date:month:2026-12");
    assert.equal(groupParam("target_date:week", "2026-12-14"), "target_date:week:2026-12-14");
    assert.equal(groupParam("target_date:day", "None"), "target_date:day:None");
    assert.equal(groupParam("target_date:year", ALL_ISSUES), undefined);
    assert.equal(groupParam("state", "s1"), undefined);
  });
});

describe("orderedDueDateGroups", () => {
  it("orders ISO buckets chronologically with None always last", () => {
    assert.deepEqual(orderedDueDateGroups(["None", "2027-01-03", "2026-12-14", ALL_ISSUES, "2026-11-30"]), [
      "2026-11-30",
      "2026-12-14",
      "2027-01-03",
      "None",
    ]);
    assert.deepEqual(orderedDueDateGroups(["2027-02", "2026-12"]), ["2026-12", "2027-02", "None"]);
    assert.deepEqual(orderedDueDateGroups(["2028", "2026", "None"]), ["2026", "2028", "None"]);
    assert.deepEqual(orderedDueDateGroups([]), ["None"]);
  });
});

describe("formatDueDateBucket", () => {
  it("formats None in English and Arabic", () => {
    assert.equal(formatDueDateBucket("day", "None", "en"), "No due date");
    assert.equal(formatDueDateBucket("week", "None", "en"), "No due date");
    assert.equal(formatDueDateBucket("month", "None", "ar"), "بلا تاريخ استحقاق");
    assert.equal(formatDueDateBucket("year", "None", "ar"), "بلا تاريخ استحقاق");
  });

  it("formats day, week, month, and year with Western digits in EN and AR", () => {
    assert.match(formatDueDateBucket("day", "2026-12-15", "en"), /Dec 15, 2026/);
    assert.match(formatDueDateBucket("day", "2026-12-15", "ar"), /15.*2026/);
    assert.doesNotMatch(formatDueDateBucket("day", "2026-12-15", "ar"), /[٠-٩]/);

    assert.match(formatDueDateBucket("week", "2026-12-14", "en"), /Dec 14.*20.*2026/);
    assert.match(formatDueDateBucket("week", "2026-12-28", "en"), /Dec 28, 2026.*Jan 3, 2027/);
    assert.match(formatDueDateBucket("week", "2026-12-14", "ar"), /14.*20.*2026/);
    assert.doesNotMatch(formatDueDateBucket("week", "2026-12-28", "ar"), /[٠-٩]/);

    assert.equal(formatDueDateBucket("month", "2026-12", "en"), "December 2026");
    assert.match(formatDueDateBucket("month", "2026-12", "ar"), /2026/);
    assert.doesNotMatch(formatDueDateBucket("month", "2026-12", "ar"), /[٠-٩]/);

    assert.equal(formatDueDateBucket("year", "2026", "en"), "2026");
    assert.equal(formatDueDateBucket("year", "2026", "ar"), "2026");
  });

  it("falls back to raw value for malformed bucket keys", () => {
    assert.equal(formatDueDateBucket("day", "2026-02-31", "en"), "2026-02-31");
    assert.equal(formatDueDateBucket("month", "2026-13", "en"), "2026-13");
    assert.equal(formatDueDateBucket("year", "bad", "en"), "bad");
  });
});

describe("mutual exclusion helpers", () => {
  it("treats identical keys and any two due-date granularities as the same family", () => {
    assert.equal(areSameGroupFamily("state", "state"), true);
    assert.equal(areSameGroupFamily("target_date:month", "target_date:week"), true);
    assert.equal(areSameGroupFamily("target_date:day", "target_date:day"), true);
    assert.equal(areSameGroupFamily("target_date:month", "state"), false);
    assert.equal(areSameGroupFamily("state", "priority"), false);
    assert.equal(areSameGroupFamily(null, "state"), false);
  });

  it("clears sub_group_by when group_by is cleared or collides", () => {
    assert.deepEqual(nextGroupUpdate(null, "state"), { group_by: null, sub_group_by: null });
    assert.deepEqual(nextGroupUpdate("state", "state"), { group_by: "state", sub_group_by: null });
    assert.deepEqual(nextGroupUpdate("target_date:month", "target_date:week"), {
      group_by: "target_date:month",
      sub_group_by: null,
    });
    assert.deepEqual(nextGroupUpdate("target_date:month", "state"), { group_by: "target_date:month" });
    assert.deepEqual(nextGroupUpdate("module", "state"), { group_by: "module" });
  });
});

describe("nested list group keys", () => {
  it("builds stable collapse/cell keys distinct from flat Kanban keys", () => {
    assert.equal(nestedSubGroupKey("2026-12", "state-1"), "list:2026-12:state-1");
    assert.notEqual(nestedSubGroupKey("2026-12", "state-1"), "state-1");
  });

  it("reads nested due-date groups cleanly via fieldGroupKey and fieldGroupsHolding", () => {
    const nested = { "2026-12": { s1: ["a"], s2: ["b"] }, None: { s1: ["c"] } };
    assert.equal(fieldGroupKey(nested, "group"), "id");
    assert.equal(fieldGroupKey(nested, "sub"), "id");
    assert.deepEqual(fieldGroupsHolding(nested, "b", "group"), ["2026-12"]);
    assert.deepEqual(fieldGroupsHolding(nested, "c", "group"), ["None"]);
    assert.deepEqual(fieldGroupsHolding(nested, "new", "group"), ["None"]);
  });
});

it("uses server groups and paging for team, including the group without a team", () => {
  assert.equal(isServerGroupKey("team"), true);
  assert.equal(groupParam("team", "abc"), "team:abc");
  assert.equal(groupParam("team", "None"), "team:None");
  assert.deepEqual(nextGroupUpdate("team", "team"), { group_by: "team", sub_group_by: null });
});
