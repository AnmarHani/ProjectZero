// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TChainStep, TStepApprover } from "../types";
import { keyOfApprover, moveStep, newStep, reachesSeveral, toApprovers } from "./chain";

const manager: TStepApprover = { kind: "role", role: "requester_manager" };
const departmentManager: TStepApprover = { kind: "role", role: "department_manager" };
const huda: TStepApprover = { kind: "person", id: "huda" };
const finance: TStepApprover = { kind: "group", id: "finance" };
const step = (...approvers: TStepApprover[]): TChainStep => ({ ...newStep(), approvers });

test("the rule matters only where several people can decide", () => {
  for (const one of [step(), step(manager), step(huda)]) assert.equal(reachesSeveral(one), false);
  for (const one of [step(finance), step(departmentManager), step(manager, huda)])
    assert.equal(reachesSeveral(one), true);
});

test("what the picker gives is what the server takes", () => {
  const approvers = [manager, huda, finance];
  const entries = approvers.map((one) => ({ kind: one.kind, id: keyOfApprover(one), label: "shown only" }));
  assert.deepEqual(toApprovers(entries), approvers);
});

test("a step moves by one place and not past the ends", () => {
  const [a, b, c] = [step(), step(), step()];
  assert.deepEqual(moveStep([a, b, c], b.key, -1), [b, a, c]);
  assert.deepEqual(moveStep([a, b, c], b.key, 1), [a, c, b]);
  assert.equal(moveStep([a, b, c], a.key, -1), null);
  assert.equal(moveStep([a, b, c], c.key, 1), null);
});
