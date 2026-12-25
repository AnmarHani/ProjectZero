// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { reduce, WAITING } from "./ask";
import type { TAction, TAskEvent } from "./ask";

const answerTo = (...events: TAskEvent[]) => events.reduce(reduce, WAITING);

const help = { key: "send-a-request", title: "Send a request", body: "1. Press New work item.", page: null };
const asked: TAskEvent = { name: "kind", data: { kind: "help", others: ["find", "do"] } };
const planned: TAskEvent[] = [
  { name: "kind", data: { kind: "do", others: ["help", "find"] } },
  { name: "plan", data: { id: "p1", expires_at: "2026-12-17T12:00:00Z", target: { kind: "personal" } } },
];
const step = (n: number): TAskEvent => ({
  name: "step",
  data: { n, kind: "personal.create", fields: { title: `Task ${n}` } } as unknown as TAction,
});

test("a help text is shown before anything is written, and a short answer may follow it", () => {
  const shown = answerTo(asked, { name: "help", data: help });
  assert.equal(shown.status, "waiting");
  assert.deepEqual(shown.help, help);
  assert.deepEqual(shown.others, ["find", "do"]);

  const written = [
    { name: "delta", data: { text: "Press " } } as const,
    { name: "delta", data: { text: "it." } } as const,
  ];
  const arriving = written.reduce(reduce, shown);
  assert.equal(arriving.status, "arriving");
  assert.equal(arriving.text, "Press it.");
  assert.equal(reduce(arriving, { name: "done", data: { seconds: 9 } }).status, "ready");
});

test("no help text fits, which is not the same as none was looked for", () => {
  assert.equal(answerTo(asked, { name: "help", data: {} }).help, null);
  assert.equal(answerTo(asked).help, undefined);
});

test("a plan arrives action by action", () => {
  const counts = [1, 2, 3].map((n) => answerTo(...planned, ...[1, 2, 3].slice(0, n).map(step)).plan?.steps.length);
  assert.deepEqual(counts, [1, 2, 3]);
  const done = answerTo(...planned, step(1), step(2), step(3), { name: "done", data: {} });
  assert.equal(done.status, "ready");
  assert.deepEqual(
    done.plan?.steps.map(({ n }) => n),
    [1, 2, 3]
  );
});

test("an error keeps what has arrived", () => {
  const lost = answerTo(...planned, step(1), { name: "error", data: { code: "ai_no_answer", message: "No answer." } });
  assert.equal(lost.status, "failed");
  assert.equal(lost.plan?.steps.length, 1);
  assert.equal(lost.error?.message, "No answer.");
});

test("an error that the AI server is not at fault for is an answer, and trying again would not help", () => {
  const answer = answerTo(...planned, { name: "error", data: { code: "cannot_do_this", message: "Not yet." } });
  assert.equal(answer.status, "ready");
});

test("stopping keeps what has arrived", () => {
  const stopped = answerTo(...planned, step(1), { name: "stopped", data: {} });
  assert.equal(stopped.status, "ready");
  assert.equal(stopped.isStopped, true);
  assert.equal(stopped.plan?.steps.length, 1);
});

test("an event of a later version changes nothing", () => {
  const before = answerTo(asked);
  assert.equal(reduce(before, { name: "sources", data: {} } as unknown as TAskEvent), before);
});

test("a clarification offers permitted actions without opening a plan", () => {
  const data = { reason: "intent" as const, actions: ["personal.create"] };
  const answer = answerTo({ name: "clarify", data }, { name: "done", data: {} });
  assert.deepEqual(answer.clarify, data);
  assert.equal(answer.plan, null);
  assert.equal(answer.status, "ready");
});
