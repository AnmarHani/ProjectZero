// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { spanIn, ticksOf } from "./weeks";

test("a bar lies on its days and is cut at the ends", () => {
  assert.deepEqual(spanIn("2026-12-07", "2026-12-20", "2026-12-14", "2026-12-20"), {
    start: 0.5,
    width: 0.5,
    startsBefore: false,
    endsAfter: false,
  });
  const cut = spanIn("2026-12-07", "2026-12-20", "2026-01-01", "2027-06-01");
  assert.deepEqual([cut.start, cut.width, cut.startsBefore, cut.endsAfter], [0, 1, true, true]);
  // One day still has its width.
  assert.equal(spanIn("2026-12-01", "2026-12-10", "2026-12-10", "2026-12-10").width, 0.1);
});

test("there are never more names of weeks than have room", () => {
  assert.deepEqual(ticksOf("2026-12-07", "2027-01-03", 6), ["2026-12-07", "2026-12-14", "2026-12-21", "2026-12-28"]);
  for (const [to, most] of [
    ["2027-05-30", 6],
    ["2027-12-05", 8],
  ] as const)
    assert.ok(ticksOf("2026-12-07", to, most).length <= most);
});
