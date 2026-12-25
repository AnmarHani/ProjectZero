// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { NO_QUICK, ownDays, quickCount, quickParams, readQuick, writeQuick } from "./quick";

const ID = "7f000000-0000-4000-8000-000000000001";

test("a link opens the same view", () => {
  const quick = { period: "this_month", compare: true, projects: [ID], people: ["@me", ID] };
  const params = writeQuick(new URLSearchParams("f=1&period=this_week"), quick);
  assert.equal(params.get("f"), "1");
  assert.deepEqual(readQuick(params), quick);
  assert.equal(quickCount(quick), 3);
});

test("what is no choice of ours is left out", () => {
  const params = new URLSearchParams({ period: "yesterday", compare: "1", project: `x,${ID},${ID}`, person: "@all" });
  assert.deepEqual(readQuick(params), { ...NO_QUICK, projects: [ID] });
});

test("own days are two days in their order", () => {
  assert.deepEqual(ownDays("2026-12-01..2026-12-31"), ["2026-12-01", "2026-12-31"]);
  for (const wrong of ["", "this_week", "2026-12-31..2026-12-01", "2026-12-01", "2026-12-01..2026-12-02..2026-12-03"])
    assert.equal(ownDays(wrong), null);
});

test("nothing chosen leaves no parameter behind", () => {
  assert.deepEqual(quickParams(NO_QUICK), {});
  assert.equal(writeQuick(new URLSearchParams("period=this_week&compare=1&project=a"), NO_QUICK).toString(), "");
  // A comparison needs a period to compare.
  assert.deepEqual(quickParams({ ...NO_QUICK, compare: true }), {});
});
