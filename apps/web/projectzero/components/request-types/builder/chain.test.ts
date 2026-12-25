// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TChainStep, TStepApprover } from "../types";
import {
  changedTarget,
  keyOfApprover,
  moveStep,
  newStep,
  normalizedStep,
  reachesSeveral,
  targetMinutes,
  toAlternatives,
  toApprovers,
} from "./chain";

const manager: TStepApprover = { kind: "role", role: "requester_manager" };
const departmentManager: TStepApprover = { kind: "role", role: "department_manager" };
const huda: TStepApprover = { kind: "person", id: "huda" };
const finance: TStepApprover = { kind: "team", id: "finance" };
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

test("legacy escalation suggests a target without enabling hand-over", () => {
  const old = { ...step(manager), target: undefined, remind_after: 30, escalate_after: 120, hand_over: true };
  const normalized = normalizedStep(old);
  assert.deepEqual(normalized.target, { minutes: 120 });
  assert.equal(normalized.hand_over, false);
  assert.equal("remind_after" in normalized, false);
  assert.equal("escalate_after" in normalized, false);
  assert.equal(normalizedStep({ ...old, target: null, hand_over: false }).target, null);
});

test("only people and teams with IDs become alternatives", () => {
  assert.deepEqual(
    toAlternatives([
      { kind: "role", id: "department_manager", label: "Department manager" },
      { kind: "person", id: "huda", label: "Huda" },
      { kind: "person", id: null, label: "Unresolved" },
      { kind: "team", id: "finance", label: "Finance" },
    ]),
    [huda, finance]
  );
});

test("valid working units become minutes and clearing the target disables hand-over", () => {
  assert.equal(targetMinutes("2", "days"), 960);
  assert.equal(targetMinutes("1.5", "hours"), 90);
  assert.equal(targetMinutes("0.0167", "hours"), 1);
  assert.equal(targetMinutes("", "hours"), null);
  assert.equal(targetMinutes("1096", "days"), null);
  assert.deepEqual(changedTarget(null), { target: null, hand_over: false });
  assert.deepEqual(changedTarget(960), { target: { minutes: 960 } });
});
