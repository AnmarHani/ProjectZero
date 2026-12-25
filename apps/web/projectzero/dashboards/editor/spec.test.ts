// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TDashboardField } from "./source-keys";
import { sourceKeys } from "./source-keys";
import {
  BUILTIN_DATES,
  BUILTIN_GROUPS,
  BUILTIN_MEASURES,
  changeKind,
  describe,
  emptySpec,
  KINDS,
  LONGEST_TEXT,
  LONGEST_TREE,
  problems,
  serializeSpec,
} from "./spec";
import type { TCardSpec } from "../types";
import {
  conditionChips,
  decodeVisitFilters,
  describeFilters,
  encodeVisitFilters,
  mergeFilterTrees,
} from "../visit-filters";

const CUSTOM_NUM_ID = "11111111-1111-4111-8111-111111111111";
const CUSTOM_DATE_ID = "22222222-2222-4222-8222-222222222222";
const CUSTOM_TEXT_ID = "33333333-3333-4333-8333-333333333333";
const CUSTOM_MONEY_ID = "44444444-4444-4444-8444-444444444444";
const CUSTOM_FORMULA_NUM_ID = "55555555-5555-4555-8555-555555555555";
const CUSTOM_HIDDEN_ID = "66666666-6666-4666-8666-666666666666";

const makeField = (
  id: string,
  type: TDashboardField["type"],
  nameEn: string,
  extra: Partial<TDashboardField> = {}
): TDashboardField => ({
  id,
  key: `customproperty_${id}`,
  type,
  scope: { kind: "organization", id: null },
  name: { en: nameEn, ar: nameEn, label: nameEn },
  help: { en: "", ar: "", label: "" },
  required: false,
  default: null,
  config: {},
  options: [],
  view_roles: [],
  edit_roles: [],
  can_edit: true,
  hidden_at: null,
  purge_at: null,
  ...extra,
});

test("changeKind between every pair of kinds produces a spec with no problems", () => {
  const startingSpecs: { label: string; spec: TCardSpec }[] = [
    ...KINDS.map((kind) => ({ label: `empty-${kind}`, spec: emptySpec(kind, "work_items") })),
    {
      label: "two-measure-bar",
      spec: {
        source: "requests",
        measures: [
          { fn: "sum", key: `customproperty_${CUSTOM_NUM_ID}` },
          { fn: "sum", key: `customproperty_${CUSTOM_MONEY_ID}` },
        ],
        combine: "divide",
        group_by: { key: "department", bucket: null },
        filters: {},
        sort: "value_desc",
        target: null,
      },
    },
    {
      label: "date-line",
      spec: {
        source: "requests",
        measures: [{ fn: "avg", key: "time_to_resolve_hours" }],
        combine: null,
        group_by: { key: "submitted_at", bucket: "week" },
        filters: { status__in: "open" },
        sort: "label",
        target: null,
      },
    },
    {
      label: "progress-target",
      spec: {
        source: "work_items",
        measures: [{ fn: "count" }],
        combine: null,
        group_by: null,
        filters: {},
        sort: "value_desc",
        target: 40,
      },
    },
  ];

  for (const { label, spec } of startingSpecs) {
    for (const targetKind of KINDS) {
      const next = changeKind(spec, targetKind);
      const found = problems(targetKind, next);
      assert.deepEqual(found, [], `${label} -> ${targetKind} produced problems: ${JSON.stringify(found)}`);
      const serialized = serializeSpec(targetKind, next);
      assert.deepEqual(problems(targetKind, serialized), []);
    }
  }
});

test("changeKind trims pie to one measure and drops combine and target", () => {
  const next = changeKind(
    {
      source: "requests",
      measures: [
        { fn: "sum", key: `customproperty_${CUSTOM_NUM_ID}` },
        { fn: "avg", key: "time_to_resolve_hours" },
      ],
      combine: "divide",
      group_by: { key: "department", bucket: null },
      target: 100,
    },
    "pie"
  );
  assert.equal(next.measures?.length, 1);
  assert.equal(next.combine, null);
  assert.equal(next.target, null);
  assert.deepEqual(next.group_by, { key: "department", bucket: null });
});

test("describe handles one and two measures, with and without a group, in English and Arabic", () => {
  const labels = {
    field: (key: string) =>
      ({
        time_to_resolve_hours: "Time to resolve",
        department: "department",
        [`customproperty_${CUSTOM_NUM_ID}`]: "Estimated price",
        [`customproperty_${CUSTOM_MONEY_ID}`]: "Budget",
      })[key] ?? key,
  };
  const labelsAr = {
    field: (key: string) =>
      ({
        time_to_resolve_hours: "مدة الحل",
        department: "القسم",
        [`customproperty_${CUSTOM_NUM_ID}`]: "السعر التقديري",
        [`customproperty_${CUSTOM_MONEY_ID}`]: "الميزانية",
      })[key] ?? key,
  };

  // Single measure, no group
  assert.equal(
    describe({ source: "requests", measures: [{ fn: "avg", key: "time_to_resolve_hours" }] }, labels, "en"),
    "Average time to resolve"
  );
  assert.equal(
    describe({ source: "requests", measures: [{ fn: "avg", key: "time_to_resolve_hours" }] }, labelsAr, "ar"),
    "متوسط مدة الحل"
  );

  // Single measure, date bucket group
  assert.equal(
    describe(
      {
        source: "requests",
        measures: [{ fn: "avg", key: "time_to_resolve_hours" }],
        group_by: { key: "submitted_at", bucket: "week" },
      },
      labels,
      "en"
    ),
    "Average time to resolve each week"
  );
  assert.equal(
    describe(
      {
        source: "requests",
        measures: [{ fn: "avg", key: "time_to_resolve_hours" }],
        group_by: { key: "submitted_at", bucket: "week" },
      },
      labelsAr,
      "ar"
    ),
    "متوسط مدة الحل كل أسبوع"
  );

  // Two measures with combine and group
  const combinedSpec: TCardSpec = {
    source: "requests",
    measures: [
      { fn: "sum", key: `customproperty_${CUSTOM_NUM_ID}` },
      { fn: "sum", key: `customproperty_${CUSTOM_MONEY_ID}` },
    ],
    combine: "divide",
    group_by: { key: "department", bucket: null },
  };
  assert.equal(describe(combinedSpec, labels, "en"), "Estimated price divided by Budget by department");
  assert.equal(describe(combinedSpec, labelsAr, "ar"), "السعر التقديري مقسومًا على الميزانية حسب القسم");

  // Two measures without combine, no group
  const pairSpec: TCardSpec = {
    source: "work_items",
    measures: [{ fn: "count" }, { fn: "avg", key: "time_to_resolve_hours" }],
  };
  assert.equal(describe(pairSpec, labels, "en"), "Tasks and average time to resolve");
  assert.equal(describe(pairSpec, labelsAr, "ar"), "المهام ومتوسط مدة الحل");
});

test("problems checks every rule of spec.py", () => {
  assert.deepEqual(problems("unknown" as never, {}), [{ path: "kind", code: "invalid_choice" }]);
  assert.deepEqual(problems("text", {}), [{ path: "spec.text", code: "required" }]);
  assert.deepEqual(problems("text", { text: "x".repeat(LONGEST_TEXT + 1) }), [
    { path: "spec.text", code: "max_length" },
  ]);
  assert.deepEqual(problems("number", {}), [{ path: "spec.source", code: "required" }]);
  assert.deepEqual(problems("number", { source: "bad" as never }), [{ path: "spec.source", code: "invalid_choice" }]);
  assert.deepEqual(problems("number", { source: "work_items", measures: [] }), [
    { path: "spec.measures", code: "measure_count" },
  ]);
  assert.deepEqual(
    problems("pie", {
      source: "work_items",
      measures: [{ fn: "count" }, { fn: "count" }],
      group_by: { key: "state__group", bucket: null },
    }),
    [{ path: "spec.measures", code: "measure_count" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "count", key: "age_days" } as never],
    }),
    [{ path: "spec.measures.0.key", code: "unknown_key" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "sum", key: "nope" }],
    }),
    [{ path: "spec.measures.0.key", code: "unknown_field" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "count" }],
      combine: "add",
    }),
    [{ path: "spec.combine", code: "combine_needs_two" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "count" }],
      group_by: { key: "state__group", bucket: null },
    }),
    [{ path: "spec.group_by", code: "not_for_kind" }]
  );
  assert.deepEqual(
    problems("bar", {
      source: "work_items",
      measures: [{ fn: "count" }],
      group_by: null,
    }),
    [{ path: "spec.group_by", code: "required" }]
  );
  assert.deepEqual(
    problems("bar", {
      source: "work_items",
      measures: [{ fn: "count" }],
      group_by: { key: "created_at", bucket: null },
    }),
    [{ path: "spec.group_by.bucket", code: "bucket_required" }]
  );
  assert.deepEqual(
    problems("bar", {
      source: "work_items",
      measures: [{ fn: "count" }],
      group_by: { key: "state__group", bucket: "week" },
    }),
    [{ path: "spec.group_by.bucket", code: "not_a_date" }]
  );
  assert.deepEqual(
    problems(
      "bar",
      {
        source: "work_items",
        measures: [{ fn: "count" }],
        group_by: { key: `customproperty_${CUSTOM_DATE_ID}`, bucket: null },
      },
      { customDateKeys: new Set([`customproperty_${CUSTOM_DATE_ID}`]) }
    ),
    [{ path: "spec.group_by.bucket", code: "bucket_required" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "count" }],
      target: 10,
    }),
    [{ path: "spec.target", code: "not_for_kind" }]
  );
  assert.deepEqual(
    problems("progress", {
      source: "work_items",
      measures: [{ fn: "count" }],
      target: null,
    }),
    [{ path: "spec.target", code: "progress_needs_target" }]
  );
  assert.deepEqual(
    problems("progress", {
      source: "work_items",
      measures: [{ fn: "count" }, { fn: "count" }],
      target: 10,
    }),
    [{ path: "spec.target", code: "progress_needs_target" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "count" }],
      sort: "bad" as never,
    }),
    [{ path: "spec.sort", code: "invalid_choice" }]
  );
  assert.deepEqual(
    problems("number", {
      source: "work_items",
      measures: [{ fn: "count" }],
      filters: { big: "a".repeat(LONGEST_TREE) },
    }),
    [{ path: "spec.filters", code: "max_length" }]
  );
});

test("sourceKeys matches the server's built-in keys and filters custom fields by type", () => {
  const fields: TDashboardField[] = [
    makeField(CUSTOM_NUM_ID, "number", "Score"),
    makeField(CUSTOM_MONEY_ID, "money", "Budget", { config: { currency: "USD" } }),
    makeField(CUSTOM_DATE_ID, "date", "Signed on"),
    makeField(CUSTOM_TEXT_ID, "text", "Notes"),
    makeField(CUSTOM_FORMULA_NUM_ID, "formula", "Total cost", { config: { result_type: "money:SAR" } }),
    makeField(CUSTOM_HIDDEN_ID, "number", "Hidden", { hidden_at: "2026-12-01T00:00:00Z" }),
  ];

  const work = sourceKeys("work_items", fields, "en");
  assert.deepEqual(
    work.groups.filter((item) => !item.isCustom && !item.isDate).map((item) => item.key),
    [...BUILTIN_GROUPS.work_items]
  );
  assert.deepEqual(
    work.dates.filter((item) => !item.isCustom).map((item) => item.key),
    [...BUILTIN_DATES.work_items]
  );
  assert.deepEqual(
    work.measures.filter((item) => !item.isCustom).map((item) => item.key),
    [...BUILTIN_MEASURES.work_items]
  );
  assert.deepEqual(
    work.measures.filter((item) => item.isCustom).map((item) => item.key),
    [`customproperty_${CUSTOM_NUM_ID}`, `customproperty_${CUSTOM_MONEY_ID}`, `customproperty_${CUSTOM_FORMULA_NUM_ID}`]
  );
  assert.deepEqual(
    work.groups.filter((item) => item.isCustom).map((item) => item.key),
    [`customproperty_${CUSTOM_DATE_ID}`]
  );

  const req = sourceKeys("requests", [], "en");
  assert.deepEqual(
    req.groups.filter((item) => !item.isDate).map((item) => item.key),
    [...BUILTIN_GROUPS.requests]
  );
  assert.deepEqual(
    req.dates.map((item) => item.key),
    [...BUILTIN_DATES.requests]
  );
  assert.deepEqual(
    req.measures.map((item) => item.key),
    [...BUILTIN_MEASURES.requests]
  );
});

test("visit filters encode, decode safely, merge, and hide unknown custom field ids", () => {
  assert.equal(encodeVisitFilters({}), null);
  const encoded = encodeVisitFilters({ priority__exact: "high" });
  assert.equal(encoded, '{"priority__exact":"high"}');
  assert.deepEqual(decodeVisitFilters(encoded), { priority__exact: "high" });
  assert.deepEqual(decodeVisitFilters("not json"), {});
  assert.deepEqual(decodeVisitFilters("[1,2,3]"), {});
  assert.deepEqual(decodeVisitFilters(`{"a":"${"x".repeat(LONGEST_TREE)}"}`), {});

  assert.deepEqual(mergeFilterTrees({}, null, undefined), {});
  assert.deepEqual(mergeFilterTrees({ priority__exact: "high" }, {}), { priority__exact: "high" });
  assert.deepEqual(
    mergeFilterTrees({ and: [{ priority__exact: "high" }, { state_group__in: "started" }] }, { status__exact: "open" }),
    { and: [{ priority__exact: "high" }, { state_group__in: "started" }, { status__exact: "open" }] }
  );

  const hiddenKey = `customproperty_${CUSTOM_HIDDEN_ID}`;
  const chips = conditionChips({ [hiddenKey + "__gt"]: "10" }, [], "en");
  assert.equal(chips.length, 1);
  assert.ok(!chips[0].label.includes(CUSTOM_HIDDEN_ID));
  assert.equal(
    describeFilters(
      { status__exact: "open" },
      [{ key: "status", label: "Status", kind: "option", options: [{ id: "open", label: "Open" }] }],
      "en"
    ),
    "Status is any of Open"
  );
});

test("clearing a progress target must not silently restore the default on save", () => {
  const cleared = serializeSpec("progress", { ...emptySpec("progress"), target: null });
  assert.deepEqual(problems("progress", cleared), [{ path: "spec.target", code: "progress_needs_target" }]);
});

test("automatic titles never show identifiers for unavailable fields", () => {
  const key = `customproperty_${CUSTOM_HIDDEN_ID}`;
  const spec: TCardSpec = { measures: [{ fn: "sum", key }], group_by: { key, bucket: null } };
  for (const locale of ["en", "ar"]) {
    assert.doesNotMatch(describe(spec, {}, locale), /customproperty_/);
    assert.match(describe(spec, { field: () => "Budget" }, locale), /Budget/);
  }
});

test("malformed visit filters are discarded before they reach the editor", () => {
  for (const tree of [{ and: [null] }, { or: "high" }, { not: [] }, { priority__in: {} }]) {
    assert.deepEqual(decodeVisitFilters(JSON.stringify(tree)), {});
  }
});

test("time measures expose their own source, translated label and unit", () => {
  const items = sourceKeys("work_items", [], "en").measures;
  assert.equal(items.find(({ key }) => key === "logged_hours")?.unit, "hours");
  assert.equal(items.find(({ key }) => key === "time_entries")?.label, "Time entries");
  assert(!items.some(({ key }) => key === "approved_hours"));
  const requests = sourceKeys("requests", [], "ar").measures;
  assert.equal(requests.find(({ key }) => key === "approval_wait_hours")?.unit, "hours");
  assert.match(requests.find(({ key }) => key === "approved_hours")?.label ?? "", /الموافقة/);
});

test("only number widgets retain an optional comparison using their source's dates", () => {
  const base = emptySpec("number", "requests");
  assert.equal("compare" in serializeSpec("number", base), false);
  for (const days of [7, 30, 90] as const) {
    const compare = { date_key: "submitted_at", days };
    const card = changeKind({ ...base, compare }, "number");
    assert.deepEqual(serializeSpec("number", card).compare, compare);
    assert.deepEqual(problems("number", card), []);
    assert.equal("compare" in changeKind(card, "bar"), false);
    assert.equal("compare" in serializeSpec("bar", card), false);
    assert.equal(problems("number", { ...card, compare: { days, date_key: "created_at" } })[0].path, "spec.compare");
  }
});

test("time reports sum hours per person or over entry dates, including a daily calendar", () => {
  const source = "time_entries";
  const byPerson = emptySpec("bar", source);
  const overTime = emptySpec("line", source);
  assert.deepEqual(byPerson.measures, [{ fn: "sum", key: "logged_hours" }]);
  assert.deepEqual(byPerson.group_by, { key: "user_id", bucket: null });
  assert.deepEqual(overTime.group_by, { key: "entry_date", bucket: "week" });
  assert.match(describe(byPerson), /^Logged time by person$/);
  assert.match(describe({ source, measures: [{ fn: "count" }] }, {}, "ar"), /سجلات الوقت/);
  const calendar = changeKind(byPerson, "calendar");
  assert.equal(calendar.date_key, "entry_date");
  assert.deepEqual(problems("calendar", calendar), []);
  assert.deepEqual(problems("line", serializeSpec("line", overTime)), []);
  const keys = sourceKeys(source, [makeField(CUSTOM_NUM_ID, "number", "Budget")], "ar");
  assert.deepEqual(
    keys.groups.map(({ key }) => key),
    ["user_id", "project_id", "client", "entry_date"]
  );
  assert.deepEqual(
    keys.measures.map(({ key, unit }) => [key, unit]),
    [["logged_hours", "hours"]]
  );
  assert.match(keys.dates[0].label, /تسجيل الوقت/);
});

test("parent item fields can filter time entries but cannot be counted repeatedly as entry amounts", () => {
  const source = "time_entries";
  const measures = [{ fn: "sum", key: `customproperty_${CUSTOM_NUM_ID}` }] as const;
  assert.equal(problems("number", { source, measures: [...measures] })[0].code, "unknown_field");
  const report = { ...emptySpec("bar", source), filters: { user_id__in: "@me" } };
  const list = changeKind(report, "task_list");
  assert.deepEqual(problems("task_list", list), []);
  assert.equal(list.source, "work_items");
  assert.deepEqual(list.filters, {});
  assert.equal(problems("task_list", { ...list, source })[0].path, "spec.source");
});

test("meeting reports support counts, booked hours and calendar selection without task fields", () => {
  const spec = emptySpec("number", "meetings");
  assert.deepEqual(spec.measures, [{ fn: "count" }]);
  assert.equal(describe(spec), "Meetings");
  assert.deepEqual(problems("number", { ...spec, measures: [{ fn: "sum", key: "meeting_hours" }] }), []);
  assert.deepEqual(problems("bar", emptySpec("bar", "meetings")), []);
  assert.equal(changeKind(spec, "calendar").date_key, "starts_at");
  assert.equal(changeKind(spec, "task_list").source, "work_items");
  const options = sourceKeys("meetings", [makeField(CUSTOM_NUM_ID, "number", "Budget")], "ar");
  assert.equal(options.measures.length, 1);
  assert.equal(options.measures[0].unit, "hours");
  assert.match(options.measures[0].label, /الاجتماعات/);
});

test("pending approvals count the reader’s decisions and group by department or the start of the wait", () => {
  const source = "pending_approvals";
  const number = emptySpec("number", source);
  assert.deepEqual(number.measures, [{ fn: "count" }]);
  assert.equal(describe(number), "Approvals waiting for you");
  assert.match(describe(number, {}, "ar"), /تنتظر قرارك/);
  assert.deepEqual(emptySpec("bar", source).group_by, { key: "department", bucket: null });
  const line = emptySpec("line", source);
  assert.deepEqual(line.group_by, { key: "waiting_since", bucket: "week" });
  const measures: TCardSpec["measures"] = [
    { fn: "avg", key: "waiting_hours" },
    { fn: "max", key: "waiting_hours" },
  ];
  assert.deepEqual(problems("line", serializeSpec("line", { ...line, measures })), []);
  assert.deepEqual(problems("number", { ...number, compare: { date_key: "waiting_since", days: 30 } }), []);
  assert.equal(
    problems("line", { ...line, group_by: { key: "waiting_since", bucket: null } })[0].code,
    "bucket_required"
  );
  const filters = { department__in: "a,b" };
  const calendar = changeKind({ ...line, filters }, "calendar");
  assert.deepEqual(calendar, { source, filters, date_key: "waiting_since" });
  const list = changeKind(calendar, "task_list");
  assert.equal(list.source, "work_items");
  assert.deepEqual(list.filters, {});
  assert.equal(problems("task_list", { ...list, source })[0].path, "spec.source");
});

test("approval widgets exclude custom fields and unrelated request measures", () => {
  const source = "pending_approvals";
  const amount = makeField(CUSTOM_NUM_ID, "number", "Budget");
  const date = makeField(CUSTOM_DATE_ID, "date", "Start");
  const keys = sourceKeys(source, [amount, date], "ar");
  assert.deepEqual(
    keys.groups.map(({ key }) => key),
    ["department", "waiting_since"]
  );
  assert.deepEqual(
    keys.measures.map(({ key, unit }) => [key, unit]),
    [["waiting_hours", "hours"]]
  );
  assert.match(keys.measures[0].label, /الانتظار/);
  for (const key of [amount.key, "approval_wait_hours"]) {
    assert.equal(problems("number", { source, measures: [{ fn: "avg", key }] })[0].code, "unknown_field");
  }
  assert.equal(problems("calendar", { source, date_key: date.key })[0].code, "unknown_field");
  assert.equal(changeKind({ source, date_key: date.key }, "calendar").date_key, "waiting_since");
  const group_by = { key: date.key, bucket: "day" } as const;
  assert.equal(problems("bar", { ...emptySpec("bar", source), group_by })[0].code, "unknown_field");
});

test("cycle history starts with daily scope and completed memberships, status hours use recorded periods", () => {
  const line = emptySpec("line", "cycle_history");
  assert.deepEqual(line.group_by, { key: "snapshot_day", bucket: "day" });
  assert.deepEqual(line.measures, [{ fn: "count" }, { fn: "sum", key: "completed_days" }]);
  assert.match(describe(line), /Daily cycle memberships/);
  assert.match(describe(line, {}, "ar"), /الدورات/);
  const byStatus = emptySpec("bar", "status_history");
  assert.deepEqual(byStatus.group_by, { key: "state_id", bucket: null });
  assert.deepEqual(byStatus.measures, [{ fn: "sum", key: "status_hours" }]);
  assert.equal(sourceKeys("status_history", [], "en").measures[0].unit, "hours");
  assert.match(describe(byStatus, {}, "ar"), /الحالة/);
  assert.equal(changeKind(byStatus, "calendar").date_key, "entered_at");
  for (const source of ["cycle_history", "status_history"] as const) {
    assert.equal(sourceKeys(source, [makeField(CUSTOM_NUM_ID, "number", "Budget")]).measures.length, 1);
    for (const kind of KINDS) {
      const card = emptySpec(kind, source);
      assert.deepEqual(problems(kind, serializeSpec(kind, card)), [], kind);
    }
  }
});

test("budget cards keep a single currency through editing, with no retrospective comparisons", () => {
  const budget = { ...emptySpec("table", "project_budgets"), currency: "KWD" };
  assert.equal(budget.group_by?.key, "project_id");
  assert.deepEqual(budget.measures, [
    { fn: "sum", key: "budget_amount" },
    { fn: "sum", key: "spent_amount" },
  ]);
  assert.match(describe(budget), /KWD/);
  assert.deepEqual(problems("table", budget), []);
  const number = serializeSpec("number", changeKind(budget, "number"));
  assert.equal(number.currency, "KWD");
  for (const currency of [undefined, "US", "usd", "USDX"])
    assert.equal(problems("number", { ...number, currency })[0]?.path, "spec.currency");
  assert.equal(
    problems("number", { ...number, compare: { date_key: "budget_updated_at", days: 30 } })[0]?.path,
    "spec.compare"
  );
  assert.equal(changeKind(budget, "calendar").source, "work_items");
  assert.equal(serializeSpec("number", { ...number, source: "work_items" }).currency, undefined);
});

test("availability reports use calendar scope and drop unsupported measures on kind changes", () => {
  const table = emptySpec("table", "availability");
  assert.equal(table.group_by?.key, "calendar_id");
  assert.deepEqual(table.measures, [
    { fn: "sum", key: "free_hours" },
    { fn: "sum", key: "open_assignments" },
  ]);
  assert.deepEqual(problems("table", serializeSpec("table", table)), []);
  for (const kind of ["line", "calendar", "task_list"] as const) {
    const changed = changeKind(table, kind);
    assert.equal(changed.source, "work_items");
    assert.deepEqual(problems(kind, changed), []);
  }
});
