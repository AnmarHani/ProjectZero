// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TDraft } from "../types";
import { withGoal, workingMinutes } from "./time-targets";

test("only whole working minutes within the allowed range are accepted, blank clears", () => {
  assert.equal(workingMinutes(" "), null);
  assert.equal(workingMinutes("1"), 1);
  assert.equal(workingMinutes(" ٥٢٥٦٠٠ "), 525600);
  assert.equal(workingMinutes("۱۲۰"), 120);
  for (const value of ["0", "-1", "525601", "1.5", "e", "1e3", "1:30"]) assert.equal(workingMinutes(value), undefined);
});

test("changing a target keeps other priorities, form answers and approval steps, including approval targets", () => {
  const draft: TDraft = {
    form: { sections: [] },
    chain: {
      steps: [
        {
          key: "review",
          name: { en: "Review", ar: "" },
          rule: "any",
          approvers: [],
          target: { minutes: 30 },
        },
      ],
    },
  };
  const opened = withGoal(draft, "none", "response", 120);
  const timed = withGoal(withGoal(opened, "urgent", "response", 10), "urgent", "resolution", 75);
  assert.deepEqual(timed.targets, { none: { response: 120 }, urgent: { response: 10, resolution: 75 } });
  assert.equal(timed.form, draft.form);
  assert.equal(timed.chain, draft.chain);
  const remaining = withGoal(timed, "urgent", "response", null);
  assert.deepEqual(remaining.targets, { none: { response: 120 }, urgent: { resolution: 75 } });
  assert.deepEqual(withGoal(remaining, "urgent", "resolution", null), opened);
  assert.deepEqual(withGoal(opened, "none", "response", null), { ...draft, targets: {} });
  assert.equal(timed.targets?.urgent?.response, 10);
});
