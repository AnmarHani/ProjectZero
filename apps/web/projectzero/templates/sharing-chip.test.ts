// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";

import type { TTemplate } from "@/projectzero/services/template.service";
import { sharingChip } from "./sharing-chip";

const sharing = (state: "private" | "shared", reach: TTemplate["sharing"]["reach"]): TTemplate["sharing"] => ({
  state,
  reach,
  audience: [],
  places: [],
});

test("the chip says how far a template reaches only to whoever may share it", () => {
  assert.deepEqual(sharingChip(sharing("private", { everyone: false, people: 0, places: 0 })), { key: "private" });
  assert.deepEqual(sharingChip(sharing("shared", null)), { key: "shared" });
  assert.deepEqual(sharingChip(sharing("shared", { everyone: true, people: 0, places: 1 })), { key: "everyone" });
  assert.deepEqual(sharingChip(sharing("shared", { everyone: false, people: 3, places: 2 })), {
    key: "people",
    count: 3,
  });
  assert.deepEqual(sharingChip(sharing("shared", { everyone: false, people: 0, places: 2 })), {
    key: "places",
    count: 2,
  });
  // Shared only with people who have since left: still shared, with nobody to count.
  assert.deepEqual(sharingChip(sharing("shared", { everyone: false, people: 0, places: 0 })), { key: "shared" });
});
