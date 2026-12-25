// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { VIEWS_ENTRY, viewHref } from "./links";

test("the view's original scope selects its canonical route regardless of the directory filter", () => {
  assert.equal(viewHref("org", "a", "ops"), "/org/projects/ops/views/a/");
  assert.equal(viewHref("org", "b", null), "/org/workspace-views/b/");
});

test("Views highlights only the directory and saved workspace views", () => {
  const url = "/org/workspace-views/";
  assert.ok(VIEWS_ENTRY.highlight(url, url));
  assert.ok(VIEWS_ENTRY.highlight("/org/workspace-views/current", url));
  for (const key of ["all-issues", "created", "assigned", "subscribed"])
    assert.ok(!VIEWS_ENTRY.highlight(url + key + "/", url));
});
