// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TFieldType } from "@/projectzero/fields/types";

export type Choice = { id: string; name: string };
export type Person = { id: string; display_name: string };

/** Where an automation belongs. The organization is a place of its own. */
export type Place = { project: string } | { department: string } | { organization: true };

const DEPARTMENT = "department:";
export const ORGANIZATION = "organization";

/** One text for each place, for lists of choices. A department may have the same ID as a project. */
export const scopeKey = (place: Place) =>
  "department" in place ? DEPARTMENT + place.department : "project" in place ? place.project : ORGANIZATION;
export const placeOf = (key: string): Place =>
  key === ORGANIZATION
    ? { organization: true }
    : key.startsWith(DEPARTMENT)
      ? { department: key.slice(DEPARTMENT.length) }
      : { project: key };

export type State = "on" | "paused" | "off";
export type Outcome = "running" | "waiting" | "done" | "failed" | "stopped" | "cancelled" | "skipped";

/** An automation as the list shows it. */
export type Row = {
  id: string;
  name: string;
  description: string;
  place: Place;
  state: State;
  stopped_because: "author_gone" | "account_paused" | "failures" | "by_hand" | null;
  author: Person;
  last_run: { at: string; outcome: Outcome } | null;
  can_edit: boolean;
  /** False for one that was made with the form of earlier versions and never published since. */
  flow: boolean;
  /** The kinds of its steps, in order. */
  steps: string[];
  problems: number;
};

export type Params = Record<string, unknown>;
export type Step = {
  id: string;
  kind: string;
  name: string;
  x: number;
  y: number;
  params: Params;
  on_error: "stop" | "continue" | "path";
  retry: { times: number; seconds: number };
  off: boolean;
  note: string;
};
export type Line = { from: string; port: string; to: string };
export type Graph = { nodes: Step[]; edges: Line[] };

export type FieldType =
  | "text"
  | "long_text"
  | "url"
  | "number"
  | "switch"
  | "choice"
  | "choices"
  | "people"
  | "project"
  | "where"
  | "status"
  | "statuses"
  | "field"
  | "changes"
  | "labels"
  | "conditions"
  | "compare"
  | "rows"
  | "inputs"
  | "repeat"
  | "duration"
  | "date"
  | "time"
  | "json"
  | "code"
  | "connection"
  | "item"
  | "cases"
  | "codes"
  | "answers"
  | "file";

/** One setting of a step, as the server describes it. A screen draws nothing that is not described here. */
export type Field = {
  key: string;
  label: string | null;
  help: string | null;
  type: FieldType;
  required: boolean;
  default: unknown;
  /** With `sample`, a choice says what the step gives when it is taken. Those of one `group` stand together. */
  options: { value: string; label: string | null; group?: string; sample?: Record<string, unknown> }[];
  templated: boolean;
  shown_if: Record<string, unknown> | null;
  source: string | null;
  item_fields: Field[];
  min: number | null;
  max: number | null;
  assignable: boolean;
  emails: boolean;
};
export type Port = { key: string; label: string };
export type Kind = {
  kind: string;
  group: string;
  label: string;
  text: string;
  icon: string;
  trigger: boolean;
  about: "task" | "request" | "input" | "body" | null;
  ports: Port[];
  ports_from: string | null;
  effect: "none" | "inside" | "outside";
  fields: Field[];
  sample: Record<string, unknown>;
  available: boolean;
  why: { code: string; message: string } | null;
};
export type Catalogue = { groups: { key: string; label: string }[]; steps: Kind[] };

export type Problem = { node: string | null; field: string | null; code: string; message: string };
export type Flow = {
  id: string;
  name: string;
  description: string;
  place: Place;
  state: State;
  stopped_because: Row["stopped_because"];
  author: Person;
  graph: Graph;
  classic: boolean;
  published: { number: number; at: string; by: Person } | null;
  changed: boolean;
  problems: Problem[];
  /** The address of each webhook, by step. */
  hooks: Record<string, string>;
  can_edit: boolean;
  updated_at: string;
};
export type Version = { number: number; at: string; by: Person; live: boolean };

export type RunRow = {
  id: string;
  flow: string;
  source: "event" | "schedule" | "webhook" | "manual" | "test";
  status: Exclude<Outcome, "skipped">;
  error: { code: string; message: string } | null;
  preview: boolean;
  until: string | null;
  author: Person;
  version: number | null;
  depth: number;
  item: { id: string; ref: string } | null;
  started_at: string;
  finished_at: string | null;
  due_at: string | null;
};
export type StepRun = {
  node: string;
  path: string;
  attempt: number;
  status: "running" | "waiting" | "done" | "failed";
  port: string | null;
  input: unknown;
  output: unknown;
  error: { code: string; message: string } | null;
  started_at: string;
  finished_at: string | null;
  due_at: string | null;
};
/** `private`: the run had the rights of somebody else, so its data stays hidden. */
export type Run = RunRow & { graph: Graph | null; steps: StepRun[]; private: boolean };
export const isOpen = ({ status }: Pick<RunRow, "status">) => status === "running" || status === "waiting";

/** A run of an automation from before the canvas. */
export type ClassicRun = {
  id: string;
  item: { id: string; ref: string } | null;
  outcome: Outcome;
  started_at: string;
  error: { message: string } | null;
};

export type Example = {
  key: string;
  title: string;
  text: string;
  group: string;
  steps: string[];
  places: ("project" | "department" | "organization")[];
  needs: string[];
  graph: Graph;
};

/** The choices at a place, for the settings of the steps. */
export type Options = {
  states: (Choice & { group: string })[];
  types?: Choice[];
  people: (Person & { assignable: boolean })[];
  fields: (Choice & { key: string; type: TFieldType; editable: boolean })[];
  projects: Choice[];
};

/** Who may use a connection. */
export type Owner = { person: true } | { organization: true } | { department: string };
export type ConnectionNeed = "hosts" | "account" | "secret";
export type ConnectionKind = {
  kind: string;
  /** Which steps take it. */
  source: string;
  label: string;
  text: string;
  /** What a person fills in. */
  needs: ConnectionNeed[];
  /** One signs in at the service instead. */
  sign_in: boolean;
  available: boolean;
  why: { code: string; message: string } | null;
};
/** An account at another service. Its secret can be given and replaced, and is never told. */
export type Connection = Choice & {
  kind: string;
  source: string;
  place: Owner;
  hosts: string[];
  account: string;
  secret_set: boolean;
  state: "ok" | "needs_secret" | "needs_sign_in" | "failed";
  problem: { code: string; message: string } | null;
  checked_at: string | null;
  updated_at: string;
};
export type Connections = { results: Connection[]; kinds: ConnectionKind[]; places: { place: Owner; label: string }[] };
/** The organization's own app at Google or Microsoft. */
export type OutsideApp = {
  client_id: string;
  secret_set: boolean;
  callback_address: string;
  ready: boolean;
  tenant?: string;
};
export type OutsideApps = Record<"google" | "microsoft", OutsideApp>;
/** What a person gives. What is left out stays as it is. */
export type ConnectionDraft = { name?: string; hosts?: string[]; account?: string; secret?: string };

export type Question = {
  id: string;
  title: string;
  text: string;
  need: "any" | "all";
  asked: number;
  by: Person;
  asked_at: string;
  due_at: string | null;
  answer: { approve: boolean; note: string; at: string } | null;
  closed: boolean;
};

export type RowFilter = { search: string; place: string; state: string; result: string };

/** The rows that the filters leave. One whose place the reader does not manage any more is left out. */
export function visibleRows(rows: Row[], places: Choice[], { search, place, state, result }: RowFilter) {
  const names = new Map(places.map((each) => [each.id, each.name]));
  const wanted = search.trim().toLocaleLowerCase();
  return rows.filter((row) => {
    const key = scopeKey(row.place);
    return (
      names.has(key) &&
      (!place || key === place) &&
      (!state || (state === "on" ? row.state === "on" : row.state !== "on")) &&
      (!result || (result === "none" ? !row.last_run : row.last_run?.outcome === result)) &&
      [row.name, row.description, row.author.display_name, names.get(key)].some((text) =>
        text?.toLocaleLowerCase().includes(wanted)
      )
    );
  });
}
