// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { areaNames } from "./model";
import { OPERATIONS, SAMPLE } from "./tests/sample";
import { indexOf, search } from "./search";

const entries = indexOf(OPERATIONS, [areaNames(SAMPLE, "en"), areaNames(SAMPLE, "ar")]);
const found = (typed: string) => search(entries, typed).map(({ id }) => id);

test("every word has to be there, in any order", () => {
  assert.deepEqual(found("  "), []);
  assert.deepEqual(found("project makes"), ["post_work_items"]);
  assert.deepEqual(found("delete work-items"), ["delete_work_item"]);
  assert.deepEqual(found("nowhere"), []);
});

test("both languages are searched, without marks and forms of letters", () => {
  assert.deepEqual(found("قائمه المشروع"), ["get_work_items"]);
  assert.deepEqual(found("الملفّات"), ["get_file", "post_import"]);
});

test("what an operation is about comes before its area, and that before its fields", () => {
  assert.deepEqual(found("files"), ["get_file", "post_import"]);
  assert.deepEqual(found("work items").slice(0, 2), ["get_by_number", "get_work_items"]);
  assert.ok(found("work items").includes("get_file"));
  assert.deepEqual(found("priority"), ["post_work_items"]);
  assert.ok(found("task").includes("get_work_items"));
});

test("an address from a log finds its operation", () => {
  assert.deepEqual(found("DELETE https://pz.example.com/api/v1/projects/8f1c/work-items/2a5d/"), ["delete_work_item"]);
});
