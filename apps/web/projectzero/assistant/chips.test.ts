// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { examplesFor } from "./chips";

const PROJECT = "/acme/projects/1c1e9f0a-5a53-4a39-9a35-3a9b5c7f2f11";
const TASKS = ["personal.create", "item.create"];

test("read-only mode offers help and work search", () => {
  assert.deepEqual(examplesFor(PROJECT + "/issues/", []), ["overdue", "request"]);
});

test("project lists offer work items to writers and personal tasks to readers", () => {
  const page = PROJECT + "/issues/";
  assert.deepEqual(examplesFor(page, TASKS), ["stickies", "work_item", "overdue", "request"]);
  assert.deepEqual(examplesFor(page, ["personal.create"]), ["stickies", "task", "overdue", "request"]);
});

test("daily work examples follow grants and never advertise administration", () => {
  assert.deepEqual(examplesFor("/acme/", [...TASKS, "department.create"]), ["stickies", "task", "overdue", "request"]);
  assert.deepEqual(examplesFor("/acme/", ["request.approve", "template.create", "template.use"]), [
    "approvals",
    "overdue",
    "request",
    "use_template",
    "new_template",
  ]);
});

test("the catalogue and Your work offer request drafts only where available", () => {
  for (const page of ["/acme/portal/", "/acme/profile/me/assigned/"]) {
    assert.ok(examplesFor(page, ["request.draft"]).includes("draft_request"));
    assert.ok(!examplesFor(page, []).includes("draft_request"));
  }
  assert.ok(examplesFor("/acme/browse/ABC-4/", []).includes("summarize"));
  assert.ok(!examplesFor("/acme/browse/ABC-4/", []).includes("split"));
});
