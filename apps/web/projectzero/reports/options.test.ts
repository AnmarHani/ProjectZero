// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TReportOptions, TReportStart } from "@/projectzero/services/reports.service";
import { inOrder, periodOf, problemOf, startWith, toggled } from "./options";

const TODAY = "2027-01-15";
const START: TReportStart = {
  today: TODAY,
  last: {},
  project: {
    name: "Website",
    starts: null,
    ends: null,
    health: { status: null, suggested: null, reasons: [], chosen: null },
  },
  phases: { module: true, cycle: false, estimates: false },
  clients: [{ id: "north", name: "Northwind" }],
};
const start = (last: TReportStart["last"] = {}, kind: "plan" | "progress" = "progress") =>
  startWith(kind, { ...START, last }, "Website", "ar");

test("a first report covers this month and leaves out names, money and estimates", () => {
  const options = start();
  assert.deepEqual([options.from, options.to, options.locale, options.client], ["2027-01-01", TODAY, "ar", "north"]);
  assert.deepEqual([options.people, options.money, options.estimates], [false, false, false]);
  assert.deepEqual(options.sections, ["status", "done", "next", "risks", "milestones"]);
  assert.equal(start({}, "plan").from, null);
});

test("the next progress report goes on where the last one ended, without its words", () => {
  const last: TReportOptions = {
    ...start(),
    title: "Weekly report",
    from: "2027-01-01",
    to: "2027-01-08",
    client: "gone",
    sections: ["risks", "status"],
    status_text: "All is well.",
    people: true,
  };
  const options = start({ progress: last });
  assert.deepEqual([options.from, options.to], ["2027-01-09", TODAY]);
  assert.deepEqual([options.title, options.client, options.status_text], ["Weekly report", null, ""]);
  assert.deepEqual([options.sections, options.people], [["risks", "status"], true]);
  assert.equal(start({ progress: { ...last, to: TODAY } }).from, "2027-01-01", "never a period that is over at once");
});

test("the periods of the calendar", () => {
  assert.deepEqual(periodOf("two_weeks", TODAY), { from: "2027-01-02", to: TODAY });
  assert.deepEqual(periodOf("last_month", TODAY), { from: "2026-12-01", to: "2026-12-31" });
  assert.deepEqual(periodOf("last_month", "2028-03-31"), { from: "2028-02-01", to: "2028-02-29" });
});

test("a section that is switched on again goes back to its place", () => {
  const options = { kind: "plan" as const, sections: ["summary" as const, "tasks" as const] };
  assert.deepEqual(toggled(options, "timeline"), ["summary", "timeline", "tasks"]);
  assert.deepEqual(toggled(options, "summary"), ["tasks"]);
  assert.deepEqual(inOrder(options), ["summary", "tasks", "milestones", "timeline"]);
});

test("what keeps a report from being made", () => {
  const options = start();
  assert.equal(problemOf(options), null);
  assert.equal(problemOf({ ...options, title: " " }), "title");
  assert.equal(problemOf({ ...options, sections: [] }), "sections");
  assert.equal(problemOf({ ...options, from: "2027-02-01" }), "days");
  assert.equal(problemOf({ ...options, sections: ["cards"] }), "cards");
});
