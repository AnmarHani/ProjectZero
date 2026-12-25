// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TAskBody } from "./ask";
import type { TMessage } from "./assistant.store";
import type { TRow } from "./confirm";

// See the explicit list of editable task kinds in follow.py. Comments and moves are final proposals.
const EDITABLE = new Set(["item.create", "personal.create", "item.change", "personal.change"]);
const TASK_ACTIONS = new Set([
  "item.create",
  "item.change",
  "item.comment",
  "personal.create",
  "personal.change",
  "personal.move",
]);

/** A follow-up can refer to the last numbered list or to the last signed task plan, never to approvals or requests. */
export function followUp(previous: TMessage | undefined): Pick<TAskBody, "lines" | "plan"> {
  const empty = { lines: [], plan: null };
  if (!previous || previous.answer.status !== "ready" || previous.answer.isStopped || previous.answer.error)
    return empty;
  const { answer, results } = previous;
  if (answer.filter)
    return { plan: null, lines: (previous.findIds ?? []).map((id, index) => ({ n: index + 1, kind: "item", id })) };
  const plan = answer.plan;
  if (
    !plan ||
    !["personal", "project"].includes(plan.target.kind) ||
    !plan.steps.length ||
    !plan.steps.every((step) => TASK_ACTIONS.has(step.kind))
  )
    return empty;
  if (!results)
    return plan.steps.every(({ kind }) => EDITABLE.has(kind))
      ? { lines: [], plan: plan.steps.map(({ signed }) => signed) }
      : empty;
  return {
    plan: null,
    lines: results.flatMap(({ n, thing, state }) =>
      state === "done" && thing?.id && ["item", "personal"].includes(thing.kind)
        ? [{ n, kind: thing.kind, id: thing.id }]
        : []
    ),
  };
}

/** Changes are restricted to the fields whose current values the server checked. */
export function proposed(row: TRow, name: string) {
  const { action } = row;
  return (
    Object.hasOwn(action.fields, name) ||
    action.needs.includes(name) ||
    action.marks.some((mark) => mark.field === name)
  );
}
