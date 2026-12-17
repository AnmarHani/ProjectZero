// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { setDefaultOptions } from "date-fns";
import { ar } from "date-fns/locale";
import { formatDate } from "./format";

const DAY = new Date(2026, 11, 7, 14, 5);
const TOKENS = ["MMM dd, yyyy", "MMM dd", "MMM d, yyyy", "yyyy-MM-dd", "hh:mm a"];

test("English is as Plane writes it", () => {
  const written = TOKENS.map((token) => formatDate(DAY, token));
  assert.deepEqual(written, ["Dec 07, 2026", "Dec 07", "Dec 7, 2026", "2026-12-07", "02:05 PM"]);
});

test("Arabic puts the day first, and what is sent to the server stays the same", () => {
  setDefaultOptions({ locale: ar });
  const written = TOKENS.map((token) => formatDate(DAY, token));
  assert.deepEqual(written, ["7 ديسمبر 2026", "7 ديسمبر", "7 ديسمبر 2026", "2026-12-07", "02:05 م"]);
});
