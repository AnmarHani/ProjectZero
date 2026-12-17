// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { examplesFor } from "./chips";

const PROJECT = "/acme/projects/1c1e9f0a-5a53-4a39-9a35-3a9b5c7f2f11";

test("a work item page offers what is done with one work item", () => {
  assert.deepEqual(examplesFor("/acme/browse/IT-142/"), ["summarize", "split", "request"]);
});

test("the lists of a project, a cycle, a module, a view and the organization offer to change work items", () => {
  const lists = ["/issues/", "/cycles/4d3f/", "/modules/4d3f", "/views/4d3f/"].map((end) => PROJECT + end);
  for (const list of [...lists, "/acme/workspace-views/all-issues/", "/acme/workspace-views"])
    assert.deepEqual(examplesFor(list), ["change", "overdue", "request"], list);
});

test("Stickies, Home and every other page offer what can be asked anywhere", () => {
  for (const page of ["/acme/stickies/", "/acme/", `${PROJECT}/cycles/`, `${PROJECT}/pages/4d3f/`, "/acme/settings/"])
    assert.deepEqual(examplesFor(page), ["stickies", "overdue", "request"], page);
});
