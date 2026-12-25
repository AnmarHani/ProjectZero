// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { renderFormattedDate } from "../datetime";

test("what has happened stands under the day of the reader, and a planned day stays that day", () => {
  process.env.TZ = "Asia/Riyadh";
  assert.equal(renderFormattedDate("2026-12-23T21:19:41.250000Z"), "Dec 24, 2026");
  assert.equal(renderFormattedDate("2026-12-23"), "Dec 23, 2026");
  assert.equal(renderFormattedDate("2026-12-23T21:59:00Z"), "Dec 23, 2026");
  process.env.TZ = "America/New_York";
  assert.equal(renderFormattedDate("2026-12-24T02:19:41.250000Z"), "Dec 23, 2026");
  assert.equal(renderFormattedDate("2026-12-24T00:00:00Z"), "Dec 24, 2026");
});
