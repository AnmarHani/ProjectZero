// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { splitLocation, withLocation } from "./source-location";
import { emptySpec, serializeSpec } from "./spec";

const priority = { priority__in: "high,urgent" };
const status = { status__in: "open" };

test("project selections survive a saved widget, including IDs absent from the current options", () => {
  const ids = ["visible", "unavailable"];
  const filters = withLocation("work_items", ids, priority);
  const saved = serializeSpec("number", { ...emptySpec("number"), filters });
  assert.deepEqual(saved.filters, { and: [{ project_id__in: "visible,unavailable" }, priority] });
  assert.deepEqual(splitLocation("work_items", saved.filters), { ids, filters: priority });
});

test("standalone and direct exact conditions open in the source selector", () => {
  assert.deepEqual(splitLocation("work_items", { project_id__exact: "alpha" }), { ids: ["alpha"], filters: {} });
  const filters = { and: [priority, { department__in: "a,b" }, status] };
  const split = splitLocation("requests", filters);
  assert.deepEqual(split.ids, ["a", "b"]);
  assert.deepEqual(split.filters, { and: [priority, status] });
  assert.deepEqual(withLocation("requests", ["b"], split.filters), {
    and: [{ department__in: "b" }, priority, status],
  });
});

test("OR and NOT stay intact when adding and clearing a department", () => {
  const dept = { department__in: "a" };
  for (const filters of [{ or: [dept, priority] }, { not: dept }, { not: { or: [dept, priority] } }]) {
    assert.deepEqual(splitLocation("requests", filters), { ids: [], filters });
    const combined = withLocation("requests", ["b", "c"], filters);
    assert.deepEqual(combined, { and: [{ department__in: "b,c" }, filters] });
    const split = splitLocation("requests", combined);
    assert.deepEqual(withLocation("requests", [], split.filters), filters);
  }
  assert.deepEqual(withLocation("requests", []), {});
});

test("only one simple condition is extracted and unrelated filters are preserved", () => {
  const other = { project_id__in: "a,b" };
  const nested = { and: [other, priority] };
  const filters = { and: [nested, { project_id__in: "b" }, other] };
  assert.deepEqual(splitLocation("work_items", filters), { ids: ["b"], filters: { and: [nested, other] } });
  assert.deepEqual(splitLocation("requests", nested), { ids: [], filters: nested });
  const original = { and: [other, nested] };
  const split = splitLocation("work_items", original);
  assert.deepEqual(withLocation("work_items", split.ids, split.filters), original);
  for (const tree of [{ ...other, ...priority }, { project_id__in: "@me" }, { project_id__exact: "a,b" }]) {
    assert.deepEqual(splitLocation("work_items", tree), { ids: [], filters: tree });
  }
});

test("approval department selections preserve the waiting date filter across editing", () => {
  const source = "pending_approvals";
  const ids = ["a", "b"];
  const filters = { waiting_since__relative: "past:7:d" };
  const saved = serializeSpec("number", {
    ...emptySpec("number", source),
    filters: withLocation(source, ids, filters),
  });
  assert.deepEqual(saved.filters, { and: [{ department__in: "a,b" }, filters] });
  assert.deepEqual(splitLocation(source, saved.filters), { ids, filters });
});
