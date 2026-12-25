// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { ratingCacheKey, ratingMode } from "./rating";

const rating = { score: 4, comment: "Fixed", rated_at: "2026-01-10T14:00:00Z", editable_until: "2026-01-17T14:00:00Z" };

test("only the rate action permits adding or changing a rating, independently of confirmation", () => {
  assert.equal(ratingMode({ actions: ["resolve"], rating: null }), "hidden");
  assert.equal(ratingMode({ actions: ["confirm", "reopen"] }), "hidden");
  assert.equal(ratingMode({ actions: ["confirm", "rate"], rating: null }), "new");
  assert.equal(ratingMode({ actions: ["rate"], rating }), "change");
  assert.equal(ratingMode({ actions: [], rating }), "read");
});

test("a private rating updates only the requester's copies of this page by ID and number", () => {
  const matches = (key: unknown) => ratingCacheKey(key, "me", "a-b", "ops-62");
  assert.ok(matches(["pz-request", "me", "OPS-62"]));
  assert.ok(matches(["pz-request", "me", "A-B"]));
  assert.ok(!matches(["pz-request", "other", "OPS-62"]));
  assert.ok(!matches(["pz-request", "me", "OPS-63"]));
  assert.ok(!matches(["pz-requests", "me", "OPS-62"]));
  assert.ok(!matches("pz-request"));
  assert.ok(!ratingCacheKey(["pz-request", undefined, "OPS-62"], undefined, "a-b", "ops-62"));
});
