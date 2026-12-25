// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { setDefaultOptions } from "date-fns";
import { ar } from "date-fns/locale";
import { formatDateRange } from "../datetime";
import { formatDate } from "./format";

const DAY = new Date(2026, 11, 7, 14, 5);
const TOKENS = ["MMM dd, yyyy", "MMM dd", "MMM d, yyyy", "yyyy-MM-dd", "hh:mm a", "h:mma"];
const RANGES = [new Date(2026, 11, 30), new Date(2026, 9, 2), new Date(2027, 0, 2)];

test("English is as Plane writes it", () => {
  const written = TOKENS.map((token) => formatDate(DAY, token));
  assert.deepEqual(written, ["Dec 07, 2026", "Dec 07", "Dec 7, 2026", "2026-12-07", "02:05 PM", "2:05PM"]);
  assert.equal(formatDateRange(DAY, RANGES[0]), "Dec 07 - 30, 2026");
});

test("Arabic puts the day first, and what is sent to the server stays the same", () => {
  setDefaultOptions({ locale: ar });
  const written = TOKENS.map((token) => formatDate(DAY, token));
  assert.deepEqual(written, ["7 ديسمبر 2026", "7 ديسمبر", "7 ديسمبر 2026", "2026-12-07", "02:05 م", "2:05 م"]);
  assert.equal(formatDateRange(DAY, RANGES[0]), "7 - 30 ديسمبر 2026");
  assert.equal(formatDateRange(RANGES[1], DAY), "2 أكتوبر - 7 ديسمبر 2026");
  assert.equal(formatDateRange(DAY, RANGES[2]), "7 ديسمبر 2026 - 2 يناير 2027");
});
