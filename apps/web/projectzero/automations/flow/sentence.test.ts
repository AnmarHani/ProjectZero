// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import filtersAr from "../../i18n/ar/filters.json";
import flowAr from "../../i18n/ar/flow.json";
import filtersEn from "../../i18n/en/filters.json";
import flowEn from "../../i18n/en/flow.json";
import type { Field, FieldType, Graph, Kind, Params, Step } from "../model";
import { newStep } from "./graph";
import { aboutOther, caseName, plain, repeatText, sentence, type Names, type Speaker } from "./sentence";

const ICU = createRequire(import.meta.resolve("@plane/i18n"))("i18next-icu").default;
const formatter = new ICU({
  parseLngForICU: (language: string) => (language === "ar" ? "ar-u-nu-latn-ca-gregory" : language),
});
formatter.init();
type Locale = "en" | "ar";
const TEXTS = { en: { flow: flowEn, filters: filtersEn }, ar: { flow: flowAr, filters: filtersAr } };
const translator =
  (locale: Locale) =>
  (key: string, values: Record<string, unknown> = {}) => {
    const [namespace, path] = key.split(":");
    const source = TEXTS[locale][namespace.slice(3) as "flow" | "filters"];
    const text = path.split(".").reduce<unknown>((node, part) => (node as Record<string, unknown>)?.[part], source);
    assert.equal(typeof text, "string", key);
    return formatter.parse(text, values, locale, namespace, key) as string;
  };

const field = (key: string, type: FieldType, more: Partial<Field> = {}): Field => ({
  key,
  type,
  label: key[0].toUpperCase() + key.slice(1),
  help: null,
  required: false,
  default: null,
  options: [],
  templated: true,
  shown_if: null,
  source: null,
  item_fields: [],
  min: null,
  max: null,
  assignable: false,
  emails: false,
  ...more,
});
const kind = (name: string, fields: Field[], more: Partial<Kind> = {}): Kind => ({
  kind: name,
  group: "tasks",
  label: `Label of ${name}`,
  text: "",
  icon: "",
  trigger: false,
  about: null,
  ports: [{ key: "next", label: "Next" }],
  ports_from: null,
  effect: "inside",
  fields,
  sample: {},
  available: true,
  why: null,
  ...more,
});
const item = field("item", "item", { default: "{{ trigger.task.id }}" });
const kinds = new Map(
  [
    kind("task_created", [], { trigger: true, sample: { task: { id: "x", title: "Order laptops" } } }),
    kind("task_status_changed", [field("from", "statuses"), field("to", "statuses")], { trigger: true }),
    kind(
      "task_date",
      [
        field("key", "field", { options: [{ value: "target_date", label: "due date" }] }),
        field("days", "number"),
        field("hour", "number"),
      ],
      { trigger: true }
    ),
    kind("task_create", [
      field("project", "project", { required: true }),
      field("title", "text", { required: true }),
      field("assignees", "people"),
    ]),
    kind("task_assign", [
      item,
      field("people", "people", { required: true }),
      field("mode", "choice", { default: "add" }),
    ]),
    kind("task_update", [
      item,
      field("changes", "changes", {
        options: [
          { value: "priority", label: "Priority" },
          { value: "target_date", label: "Due date" },
        ],
      }),
    ]),
    kind("notify", [field("to", "people", { required: true }), field("text", "long_text", { required: true })]),
    kind("wait", [
      field("mode", "choice", { default: "duration" }),
      field("duration", "duration", { default: { amount: 1, unit: "days" }, shown_if: { mode: "duration" } }),
      field("date", "date", { shown_if: { mode: "date" } }),
      field("time", "time", { default: "09:00", shown_if: { mode: ["date", "time"] } }),
      field("workdays_only", "switch", { default: true, shown_if: { mode: "time" } }),
    ]),
    kind("if", [
      field("about", "choice", { default: "values" }),
      field("compare", "compare", { shown_if: { about: "values" } }),
      field("conditions", "conditions", { shown_if: { about: "task" } }),
    ]),
    kind("http", [field("url", "url", { required: true }), field("connection", "connection")]),
    kind("slack_message", [
      field("connection", "connection", { required: true }),
      field("text", "long_text", { required: true }),
    ]),
    kind("sheets_update", [field("sheet", "text"), field("column", "text"), field("is", "text")]),
    kind("ai_write", [field("instruction", "long_text", { required: true }), field("about", "long_text")]),
    kind("something_new", [field("address", "text", { required: true })]),
    kind("request_create", [
      field("type", "choice", { required: true, options: [{ value: "t1", label: "New laptop", group: "IT" }] }),
      field("title", "text", { required: true }),
      field("answers", "answers"),
    ]),
  ].map((each) => [each.kind, each])
);
const NAMES: Record<string, string> = {
  p1: "Website",
  u1: "Omar",
  u2: "Lina",
  u3: "Sara",
  "group:completed": "Completed",
  s1: "Review",
  c1: "Team channel",
};
const known = (id: string) => NAMES[id];
const names: Names = {
  person: known,
  project: known,
  place: known,
  status: known,
  type: known,
  connection: known,
  field: () => undefined,
  option: () => undefined,
};

const at = { x: 0, y: 0 };
/** The step stands after a trigger and a step that creates a task. */
function pieces(name: string, params: Params, locale: Locale = "en") {
  const step = { ...newStep("n3", kinds.get(name)!, at), params };
  const maker = { ...newStep("n2", kinds.get("task_create")!, at), name: "Ask IT" };
  const graph: Graph = {
    nodes: [newStep("n1", kinds.get("task_created")!, at), maker, step],
    edges: [
      { from: "n1", port: "next", to: "n2" },
      { from: "n2", port: "next", to: "n3" },
    ],
  };
  const speaker: Speaker = { graph, kinds, names, t: translator(locale), locale };
  return { said: sentence(step, kinds.get(name), speaker), other: aboutOther(step, kinds.get(name), speaker) };
}
const says = (name: string, params: Params, locale?: Locale) => plain(pieces(name, params, locale).said);

test("a step says what it does with its settings", () => {
  const people = [{ person: "u1" }, { person: "u2" }, { person: "u3" }];
  assert.equal(says("task_assign", { people }), "Assign to Omar and 2 more");
  assert.equal(says("task_assign", { people: ["assignees"], mode: "replace" }), "Assign only to the assignees");
  assert.equal(says("task_assign", { people: ["starter"] }), "Assign to whoever started it");
  assert.equal(
    says("task_create", { project: "p1", title: "Laptop for {{ trigger.task.title }}", assignees: [{ person: "u1" }] }),
    "Create “Laptop for Task › Title” in Website for Omar"
  );
  assert.equal(
    says("task_status_changed", { to: ["group:completed", "s1"] }),
    "When a task moves to Completed and Review"
  );
  assert.equal(says("task_status_changed", {}), "When a task changes its status");
  assert.equal(
    says("task_date", { key: "target_date", days: -1, hour: 9 }),
    "One day before the due date of a task, at 9:00 AM"
  );
  assert.equal(says("task_update", { changes: [{ key: "priority", value: "high" }] }), "Set Priority to High");
  assert.equal(
    says("task_update", { changes: [{ key: "target_date", value: "{{ today | add_workdays: 3 }}" }] }),
    "Set Due date to 3 working days later"
  );
  assert.equal(says("wait", { duration: { amount: 2, unit: "hours" } }), "Wait 2 hours");
  assert.equal(says("wait", { mode: "time", time: "08:30" }), "Wait until 8:30 AM on a working day");
  assert.equal(
    says("if", { compare: { all: [{ left: "{{ trigger.task.priority }}", op: "is", right: "high" }] } }),
    "If Task › Priority is high"
  );
});

test("a step that sends a request names the form", () => {
  assert.equal(says("request_create", { type: "t1" }), "Send a request: New laptop");
  assert.equal(
    says("request_create", { type: "t1", title: "For {{ trigger.task.title }}", answers: { q1: "x" } }),
    "Send a request: New laptop, “For Task › Title”"
  );
  assert.equal(says("request_create", {}), "Send a request: Type");
});

test("a step in another service names the connection and never its address", () => {
  assert.equal(
    says("slack_message", { connection: "c1", text: "Done: {{ trigger.task.title }}" }),
    "Write in Team channel: Done: Task › Title"
  );
  assert.equal(says("slack_message", { text: "Done" }), "Write in Connection: Done");
  assert.equal(
    says("http", { url: "https://api.example.com/{{ trigger.task.title }}" }),
    "Call https://api.example.com/Task › Title"
  );
  assert.equal(
    says("sheets_update", { sheet: "Orders", column: "Number", is: "{{ trigger.task.title }}" }),
    "Change the row of Orders where Number is Task › Title"
  );
  assert.equal(says("ai_write", { instruction: "A short thank you", about: "x" }), "Write with AI: A short thank you");
});

test("it says the same in Arabic", () => {
  assert.equal(says("task_assign", { people: [{ person: "u1" }] }, "ar"), "تكليف Omar");
  assert.match(says("wait", { duration: { amount: 2, unit: "hours" } }, "ar"), /ساعتين|ساعتان/);
  for (const name of kinds.keys()) assert.ok(says(name, {}, "ar"));
});

test("a missing setting is a gap, and a name that is not known does not show its ID", () => {
  const { said } = pieces("notify", { text: "Ready" });
  assert.deepEqual(
    said.filter(({ type }) => type !== "word").map(({ type, text }) => [type, text]),
    [
      ["gap", "whom"],
      ["value", "Ready"],
    ]
  );
  assert.equal(says("task_assign", { people: [{ person: "secret-id" }] }), "Assign to Not available");
});

test("a step that came later speaks through its label and first setting", () => {
  assert.equal(
    says("something_new", { address: "https://example.com" }),
    "Label of something_new: https://example.com"
  );
});

test("another task than the first one is named below", () => {
  const people = [{ person: "u1" }];
  assert.equal(pieces("task_assign", { people }).other, "");
  assert.equal(pieces("task_assign", { people, item: "{{ steps.n2.task.id }}" }).other, "With the result of “Ask IT”");
  assert.equal(pieces("task_assign", { people, item: "WEB-12" }).other, "About WEB-12");
});

test("a schedule reads like a sentence", () => {
  const usual = { step: 1, time: "09:00", weekdays: [], day: 1, workdays_only: false };
  const said = (more: object, locale: Locale = "en") =>
    repeatText({ ...usual, ...more }, { t: translator(locale), locale });
  assert.equal(said({ every: "week", weekdays: [6, 1] }), "Every week on Sunday and Tuesday at 9:00 AM");
  assert.equal(said({ every: "month", day: 31, step: 2 }), "On the last day, every 2 months at 9:00 AM");
  assert.equal(said({ every: "day", workdays_only: true }), "Every day at 9:00 AM, only on working days");
  assert.equal(said({ every: "minutes", step: 15 }), "Every 15 minutes");
  assert.match(said({ every: "week", weekdays: [6] }, "ar"), /كل أسبوع: الأحد/);
});

test("a branch for a priority has the name that people read", () => {
  const t = translator("ar");
  const step = (value: string) => ({ id: "n1", kind: "switch", params: { value } }) as unknown as Step;
  assert.equal(caseName("high", step("{{ trigger.request.priority }}"), t), filtersAr.priority.high);
  assert.equal(caseName("high", step("{{ trigger.request.title }}"), t), "high");
  assert.equal(caseName("{{ steps.n2.size }}", step("{{ trigger.task.priority }}"), t), "{{ steps.n2.size }}");
});
