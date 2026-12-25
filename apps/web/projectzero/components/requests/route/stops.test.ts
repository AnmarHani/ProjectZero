// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TPortalStep } from "@/projectzero/services/portal.service";
import type { TRouteStep, TRouteStop, TStopState } from "../types";
import { fromChain, toStops } from "./stops";

const MANAGER = { en: "Manager approval", ar: "", label: "Manager approval" };
const BUDGET = { en: "IT budget", ar: "", label: "IT budget" };
const [SARA, OMAR, HUDA, LINA] = ["Sara", "Omar", "Huda", "Lina"].map((name) => ({ id: name, display_name: name }));
const [SENT, FIRST, SECOND] = ["2026-12-14T08:00:00Z", "2026-12-15T08:00:00Z", "2026-12-16T08:00:00Z"];

const step = (number: number, state: TStopState, values: Partial<TRouteStep> = {}): TRouteStep => ({
  kind: "step",
  number,
  name: number === 1 ? MANAGER : BUDGET,
  rule: "any",
  state,
  skip_reason: null,
  flagged: false,
  since: null,
  approvers: [],
  decisions: [],
  progress: { approved: 0, of: 1 },
  ...values,
});
const route = (steps: TRouteStep[], work: TStopState = "not_started"): TRouteStop[] => [
  { kind: "submitted", state: "finished", at: SENT, by: SARA },
  ...steps,
  { kind: "work", state: work },
  { kind: "done", state: "not_started" },
];
const approved = step(1, "finished", {
  since: SENT,
  approvers: [
    { ...OMAR, state: "decided" },
    { ...LINA, state: "superseded" },
  ],
  decisions: [{ by: OMAR, decision: "approve", comment: "", at: FIRST }],
});
const states = (stops: { state: TStopState }[]) => stops.map(({ state }) => state);

test("waiting at the first of two steps", () => {
  const stops = toStops(
    route([
      step(1, "current", {
        since: SENT,
        approvers: [
          { ...OMAR, state: "waiting" },
          { ...LINA, state: "waiting" },
          { ...SARA, state: "removed" },
        ],
      }),
      step(2, "not_started", { approvers: [{ ...HUDA, state: "upcoming" }] }),
    ]),
    "IT"
  );
  assert.deepEqual(states(stops), ["finished", "current", "not_started", "not_started", "not_started"]);
  assert.deepEqual(
    stops.map(({ title }) => title),
    [
      { kind: "submitted" },
      { kind: "step", number: 1, name: MANAGER },
      { kind: "step", number: 2, name: BUDGET },
      { kind: "work", department: "IT" },
      { kind: "done" },
    ]
  );
  assert.deepEqual(
    stops.map(({ lines }) => lines),
    [
      [
        { key: "people", names: ["Sara"] },
        { key: "sent", at: SENT },
      ],
      [
        { key: "any_of", names: ["Omar", "Lina"] },
        { key: "waiting", since: SENT },
      ],
      [{ key: "people", names: ["Huda"] }],
      [],
      [],
    ]
  );
});

test("approved and open", () => {
  const stops = toStops(route([approved], "current"), "IT");
  assert.deepEqual(states(stops), ["finished", "finished", "current", "not_started"]);
  assert.deepEqual(stops[1].lines, [
    { key: "people", names: ["Omar"] },
    { key: "approve", at: FIRST },
  ]);
});

test("rejected at the second step, with the reason", () => {
  const decisions = [{ by: HUDA, decision: "reject" as const, comment: "No budget left.", at: SECOND }];
  const stops = toStops(
    route([approved, step(2, "rejected", { approvers: [{ ...HUDA, state: "decided" }], decisions })]),
    "IT"
  );
  assert.deepEqual(states(stops), ["finished", "finished", "rejected", "not_started", "not_started"]);
  assert.deepEqual(stops[2].lines, [
    { key: "people", names: ["Huda"] },
    { key: "reject", at: SECOND },
    { key: "comment", text: "No budget left." },
  ]);
});

test("sent back: the next step will not ask anybody", () => {
  const decisions = [{ by: OMAR, decision: "send_back" as const, comment: "Which system?", at: FIRST }];
  const stops = toStops(
    route([
      step(1, "sent_back", { decisions, approvers: [{ ...OMAR, state: "decided" }] }),
      step(2, "not_started", { approvers: [{ ...HUDA, state: "cancelled" }] }),
    ]),
    "IT"
  );
  assert.deepEqual(stops[1].lines.at(-1), { key: "comment", text: "Which system?" });
  assert.deepEqual(stops[2], { state: "not_started", title: { kind: "step", number: 2, name: BUDGET }, lines: [] });
});

test("a step that the managers got, and one that nobody can decide", () => {
  const managers = step(1, "current", { flagged: true, since: SENT, approvers: [{ ...OMAR, state: "waiting" }] });
  assert.deepEqual(toStops([managers], "IT")[0].lines, [
    { key: "people", names: ["Omar"] },
    { key: "waiting", since: SENT },
    { key: "flagged" },
  ]);
  assert.deepEqual(toStops([step(1, "current", { since: SENT })], "IT")[0].lines, [
    { key: "nobody" },
    { key: "waiting", since: SENT },
  ]);
});

test("everyone must approve, and one of two has", () => {
  const half = step(1, "current", {
    rule: "all",
    since: SENT,
    approvers: [
      { ...OMAR, state: "decided" },
      { ...HUDA, state: "waiting" },
    ],
    decisions: [{ by: OMAR, decision: "approve", comment: "", at: FIRST }],
    progress: { approved: 1, of: 2 },
  });
  assert.deepEqual(toStops([half], "IT")[0].lines, [
    { key: "people", names: ["Omar"] },
    { key: "approve", at: FIRST },
    { key: "people", names: ["Huda"] },
    { key: "waiting", since: SENT },
    { key: "progress", approved: 1, of: 2 },
  ]);
});

test("a step that was passed over says why", () => {
  const reason = { only_when: { not: { price__gt: "1500" } }, operands: [] };
  assert.deepEqual(toStops([step(1, "skipped", { skip_reason: reason })], "IT")[0].lines, [{ key: "skipped", reason }]);
});

test("before sending, a step that the answers skip is there too", () => {
  const written = { number: 1, name: MANAGER, rule: "any" as const, approvers: [{ label: "Omar", count: null }] };
  assert.deepEqual(
    states(
      fromChain(
        [
          { ...written, isSkipped: true },
          { ...written, number: 2 },
        ],
        "IT"
      )
    ),
    ["skipped", "not_started", "not_started", "not_started"]
  );
});

test("a late step can name people who received hand-over alongside the original approver", () => {
  const late = step(1, "current", {
    since: SENT,
    late_minutes: 90,
    handed_over_at: FIRST,
    approvers: [
      { ...OMAR, state: "waiting", as: "approver" },
      { ...HUDA, state: "waiting", as: "alternative" },
    ],
  });
  const [shown] = toStops([late], "IT");
  assert.deepEqual(shown.lines, [
    { key: "any_of", names: ["Omar", "Huda"] },
    { key: "waiting", since: SENT },
    { key: "late", minutes: 90 },
    { key: "handed_over", names: ["Huda"], at: FIRST },
  ]);
});

test("decisions identify who is acting as an alternative", () => {
  const [shown] = toStops(
    [
      step(1, "finished", {
        approvers: [{ ...HUDA, state: "decided", as: "alternative" }],
        decisions: [{ by: HUDA, decision: "approve", comment: "", at: SECOND }],
        late_minutes: 0,
        handed_over_at: FIRST,
      }),
    ],
    "IT"
  );
  assert.deepEqual(shown.lines, [
    { key: "alternate_decider", name: "Huda" },
    { key: "approve", at: SECOND },
    { key: "late", minutes: 0 },
    { key: "handed_over", names: ["Huda"], at: FIRST },
  ]);
});

test("before sending, the people are named as the manager wrote them", () => {
  const person = { label: "Omar", count: null };
  const role = { label: "Your manager", count: null };
  const group = { label: "Finance approvers", count: 4 };
  const linesFor = (rule: TPortalStep["rule"], approvers: TPortalStep["approvers"]) =>
    fromChain([{ number: 1, name: MANAGER, rule, approvers }], "IT")[0].lines;

  assert.deepEqual(linesFor("any", [person]), [{ key: "people", names: ["Omar"] }]);
  assert.deepEqual(linesFor("all", [role]), [{ key: "people", names: ["Your manager"] }]);
  assert.deepEqual(linesFor("any", [group]), [{ key: "any_of", names: ["Finance approvers"] }]);
  assert.deepEqual(linesFor("all", [role, group]), [{ key: "all_of", names: ["Your manager", "Finance approvers"] }]);

  const stops = fromChain([{ number: 1, name: MANAGER, rule: "any", approvers: [person] }], "IT");
  assert.deepEqual(states(stops), ["not_started", "not_started", "not_started"]);
  assert.deepEqual(stops[1].title, { kind: "work", department: "IT" });
});

test("somebody decides for an approver on leave", () => {
  const waiting = step(1, "current", {
    since: SENT,
    approvers: [{ ...OMAR, state: "waiting", stand_in: LINA }],
  });
  assert.deepEqual(toStops([waiting], "IT")[0].lines, [
    { key: "people", names: ["Omar"] },
    { key: "can_decide_for", name: "Lina", other: "Omar" },
    { key: "waiting", since: SENT },
  ]);

  const decided = step(1, "finished", {
    rule: "all",
    since: SENT,
    approvers: [
      { ...OMAR, state: "decided" },
      { ...LINA, state: "superseded" },
    ],
    decisions: [{ by: LINA, for: OMAR, also_counts_for: [LINA], decision: "approve", comment: "", at: FIRST }],
    progress: { approved: 2, of: 2 },
  });
  assert.deepEqual(toStops([decided], "IT")[0].lines, [
    { key: "decided_for", name: "Lina", other: "Omar" },
    { key: "approve", at: FIRST },
    { key: "counts_for", names: ["Lina"] },
  ]);
});
