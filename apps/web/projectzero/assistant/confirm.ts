// SPDX-License-Identifier: AGPL-3.0-only

import { reviewRequests } from "./request-review";
import { proposed } from "./follow-up";
import { isEqual } from "lodash-es";
import type { TRunStep } from "@/projectzero/services/assistant.service";
import type { TAction, TResult } from "./ask";

/** The two kinds that make a new task. "Create in" turns one into the other. */
export const CREATES = ["item.create", "personal.create"];

/** The fields of a new work item that a personal task has under another name. */
const TWINS: Record<string, string> = { description: "notes", target_date: "due_on" };
const twinOf = (name: string) => TWINS[name] ?? Object.keys(TWINS).find((key) => TWINS[key] === name);

/** What a new task needs, as `actions.py` registers it. Other kinds say it in `needs`. */
const NEEDED: Record<string, string[]> = {
  "item.create": ["project_id", "title"],
  "item.comment": ["text"],
  "personal.move": ["project_id"],
  "personal.create": ["title"],
};

/** What belongs to one project, so it goes when the task moves to another. */
const OF_THE_PROJECT = ["state_id", "label_ids", "cycle_id", "module_ids"];

/** One action of the plan as the window holds it. */
export type TRow = {
  action: TAction;
  /** What the person changed, by field. A new work item with `project_id: null` becomes a personal task. */
  changes: Record<string, unknown>;
  /** Everyone who can read the destination, including people who cannot be assigned tasks. */
  moveReaders?: number;
  checked: boolean;
  /** "Change it anyway", after the value was changed since the plan was made. */
  anyway: boolean;
  /** Fields that were emptied because the task moved to a place that does not have their value. */
  cleared: string[];
  /** What the last Confirm did with it. */
  result: TResult | null;
};

export const isEmpty = (value: unknown) =>
  value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0);

/** The kind that runs: a new task follows the place it is created in. */
export const kindOf = ({ action, changes }: TRow): string => {
  if (!CREATES.includes(action.kind) || !("project_id" in changes)) return action.kind;
  return changes.project_id ? "item.create" : "personal.create";
};

/** The value the row runs with: what the person set, else what was proposed, else the same under its other name. */
export const valueOf = ({ action, changes }: TRow, name: string): unknown => {
  if (name in changes) return changes[name];
  if (!isEmpty(action.fields[name])) return action.fields[name];
  const twin = twinOf(name);
  if (!twin) return action.fields[name] ?? null;
  return (twin in changes ? changes[twin] : action.fields[twin]) ?? null;
};

/** The text that a new task takes along besides its title, with the field that holds it. */
export const textOf = (row: TRow): { name: string; text: string } | null => {
  if (!CREATES.includes(row.action.kind)) return null;
  const name = "notes" in row.action.fields ? "notes" : "description";
  const text = String(valueOf(row, name) ?? "").trim();
  return text && text !== String(valueOf(row, "title") ?? "").trim() ? { name, text } : null;
};

/** The project a new task goes into, or `null` for a personal task. */
export const placeOf = (row: TRow): string | null =>
  ["item.create", "personal.move"].includes(kindOf(row))
    ? ((valueOf(row, "project_id") as string | null) ?? null)
    : kindOf(row).startsWith("item.")
      ? (row.action.thing?.project_id ?? row.action.readers?.project_id ?? null)
      : null;

/** The needed fields that are still empty. */
export const missing = (row: TRow): string[] => {
  const kind = kindOf(row);
  if (kind === "request.send" || kind === "request.draft") return [];
  const required = new Set(NEEDED[kind] ?? row.action.needs);
  if (kind.endsWith(".change") && proposed(row, "title")) required.add("title");
  return [...required].filter((name) => {
    const value = valueOf(row, name);
    if (name === "text") return typeof value !== "string" || !value.trim() || value.length > 2000;
    if (name === "title" && typeof value === "string") return !value.trim() || value.length > 255;
    return isEmpty(value);
  });
};

export const isDone = (row: TRow) => row.result?.state === "done";

/** A row that can be checked now. */
export const canCheck = (row: TRow) =>
  row.action.can_run &&
  (row.action.kind !== "personal.move" || Boolean(row.moveReaders)) &&
  !["approval_changed", "request_changed", "move_changed", "type_closed"].includes(row.result?.code ?? "") &&
  !isDone(row) &&
  missing(row).length === 0;

export const isChecked = (row: TRow) => row.checked && canCheck(row);

export const rowsOf = (steps: TAction[]): TRow[] =>
  reviewRequests(
    steps.map((action) => {
      const row: TRow = { action, changes: {}, checked: false, anyway: false, cleared: [], result: null };
      if (action.kind === "personal.move" && action.readers && action.readers.project_id === placeOf(row))
        row.moveReaders = action.readers.members;
      return {
        ...row,
        checked: action.checked && action.kind !== "request.send" && canCheck(row),
      };
    })
  );

/** The numbers of the rows that wait for row `n`, and those that wait for them. */
export const dependentsOf = (rows: TRow[], n: number): Set<number> => {
  const found = new Set<number>();
  const visit = (upper: number) =>
    rows
      .filter(({ action }) => action.after.includes(upper) && !found.has(action.n))
      .forEach(({ action }) => {
        found.add(action.n);
        visit(action.n);
      });
  visit(n);
  return found;
};

/** The numbers of the rows that row `n` waits for, and those that they wait for. */
const awaitedBy = (rows: TRow[], n: number): Set<number> => {
  const found = new Set<number>();
  const visit = (lower: number) =>
    rows
      .find(({ action }) => action.n === lower)
      ?.action.after.filter((upper) => !found.has(upper))
      .forEach((upper) => {
        found.add(upper);
        visit(upper);
      });
  visit(n);
  return found;
};

/** Unchecking a row unchecks what waits for it; checking it checks what it waits for. */
export const toggle = (rows: TRow[], n: number, checked: boolean): TRow[] => {
  const also = checked ? awaitedBy(rows, n) : dependentsOf(rows, n);
  return rows.map((row) => {
    if (row.action.n !== n && !also.has(row.action.n)) return row;
    // A row that waits for a done one needs nothing more of it.
    if (checked && !canCheck(row)) return row;
    return { ...row, checked, anyway: checked && row.result?.state === "changed" ? true : row.anyway };
  });
};

export type TSelection = { count: number; of: number; state: "all" | "none" | "some" };

/** How many of the rows that can be checked are. "Select all" shows the state. */
export const selection = (rows: TRow[]): TSelection => {
  const of = rows.filter(
    (row) =>
      canCheck(row) || (!isDone(row) && row.action.kind === "request.send" && row.action.why_not === "answers_missing")
  ).length;
  const count = rows.filter(isChecked).length;
  return { count, of, state: count === 0 ? "none" : count === of ? "all" : "some" };
};

/** "Select all": checks every row that can be, or unchecks all when all are. */
export const toggleAll = (rows: TRow[]): TRow[] => {
  const on = rows.some((row) => canCheck(row) && !row.checked);
  return rows.map((row) => (canCheck(row) ? { ...row, checked: on } : row));
};

/**
 * Sets a field. A new task that moves to another place loses what belongs to the old one, and people who are not
 * members there when `members` is known; each such field is marked.
 */
export const change = (row: TRow, name: string, value: unknown, members?: string[] | null): TRow => {
  const changed: TRow = { ...row, changes: { ...row.changes, [name]: value } };
  if (name === "project_id" && row.action.kind === "personal.move")
    return { ...changed, moveReaders: value && members ? new Set(members).size : undefined };
  if (name !== "project_id") {
    return { ...changed, cleared: row.cleared.filter((field) => field !== name) };
  }
  if ((value ?? null) === placeOf(row)) return row;
  // A personal task takes "done" from the status, and the server leaves out what it has no field for.
  if (!value) return changed;
  const cleared = OF_THE_PROJECT.filter((field) => !isEmpty(valueOf(row, field)));
  for (const field of OF_THE_PROJECT) changed.changes[field] = null;
  const people = (valueOf(row, "assignee_ids") as string[] | null) ?? [];
  const kept = members ? people.filter((id) => members.includes(id)) : people;
  if (kept.length !== people.length) {
    changed.changes.assignee_ids = kept;
    cleared.push("assignee_ids");
  }
  return { ...changed, cleared: [...new Set([...row.cleared, ...cleared])] };
};

/** Update a row and revalidate any dependent send action against the edited draft. */
export function changeField(rows: TRow[], n: number, name: string, value: unknown) {
  return reviewRequests(rows.map((row) => (row.action.n === n ? change(row, name, value) : row)));
}

/** "Create in": every new task of the plan goes into the project, or becomes a personal task with `null`. */
export const setPlace = (rows: TRow[], project: string | null, members?: string[] | null): TRow[] =>
  rows.map((row) =>
    CREATES.includes(row.action.kind) && !isDone(row) ? change(row, "project_id", project, members) : row
  );

/** The place that "Create in" shows: that of every new task, or `undefined` when they differ or there are none. */
export const commonPlace = (rows: TRow[]): string | null | undefined => {
  const places = new Set(rows.filter(({ action }) => CREATES.includes(action.kind)).map(placeOf));
  return places.size === 1 ? [...places][0] : undefined;
};

/** The marks the person still has to look at: one whose field they set since is gone. */
export const marksOf = (row: TRow): TAction["marks"] => [
  ...row.action.marks.filter(({ field }) => !(field in row.changes)),
  ...row.cleared.map((field) => ({ field, code: "cleared", word: "" })),
];

/** What Confirm sends: the checked rows, each as it was signed, with only what differs from the proposal. */
export const stepsOf = (rows: TRow[]): TRunStep[] =>
  rows.filter(isChecked).map((row) => {
    const { action, changes } = row;
    const fields = Object.fromEntries(
      Object.entries(changes).filter(([name, value]) => !isEqual(value ?? null, action.fields[name] ?? null))
    );
    return { signed: action.signed, fields, anyway: row.anyway };
  });

/**
 * The rows after a Confirm. A done row is locked. A failed row stays checked, so that it can be corrected and confirmed
 * again; a row whose value changed meanwhile waits for "Change it anyway".
 */
export const withResults = (rows: TRow[], results: TResult[]): TRow[] =>
  reviewRequests(
    rows.map((row) => {
      const result = results.find(({ n }) => n === row.action.n);
      if (!result) return row;
      return {
        ...row,
        result,
        checked: result.state === "failed" || result.state === "needs_step" || result.state === "unconfirmed",
        anyway: false,
      };
    })
  );

/** How many rows were done and how many were not, of those that ran. */
export const tally = (rows: TRow[]) => ({
  done: rows.filter(isDone).length,
  notDone: rows.filter(({ result }) => result && result.state !== "done").length,
});
