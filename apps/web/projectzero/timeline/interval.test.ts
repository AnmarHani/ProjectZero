// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { intervalText } from "./interval";

const text = (start_date: string | null, target_date: string | null, locale = "en") =>
  intervalText({ start_date, target_date }, locale)?.replace(/\s/g, " ");

test("dates of a bar", () => {
  assert.equal(text("2026-12-06", "2026-12-12"), "Dec 6 – 12");
  assert.equal(text("2026-12-24", "2027-01-01"), "Dec 24, 2026 – Jan 1, 2027");
  assert.equal(text("2026-12-06", "2026-12-06"), "Dec 6");
  assert.equal(text(null, "2026-12-06"), "Dec 6");
  assert.equal(text("2026-12-12", "2026-12-06"), "Dec 12 – Dec 6");
  assert.equal(text(null, null), undefined);
  assert.match(text("2026-12-24", "2027-01-01", "ar")!, /24.*2026.*1.*2027/);
});
