// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { buildCondition, operatorsFor, parseCondition } from "@/projectzero/components/condition-builder/operators";
import type { TConditionProperty } from "@/projectzero/components/condition-builder/types";
import en from "@/projectzero/i18n/en/dashboards.json";
import ar from "@/projectzero/i18n/ar/dashboards.json";
import { problems, serializeSpec } from "./editor/spec";
import { questions, questionKeys, matchesQuestion, suggestedTitle } from "./question-presets";
import { documentVariable } from "./text-variables";

test("every preset is editable, valid and described in both languages", () => {
  for (const key of questionKeys) {
    const { kind, spec } = questions[key];
    assert.deepEqual(problems(kind, spec), [], key);
    assert.deepEqual(problems(kind, serializeSpec(kind, spec)), [], key);
    for (const locale of [en, ar]) {
      assert.ok(locale.presets[key].question);
      assert.ok(locale.presets[key].scope);
    }
  }
});

test("question search combines source and scope and ignores Arabic vowel marks", () => {
  assert.ok(matchesQuestion("  HOURS   logged  ", en.presets.logged.question));
  assert.ok(matchesQuestion("ASSIGNEE", en.presets.unassigned.question));
  assert.ok(matchesQuestion("طلبات ساعات", ar.editor.sources.requests, ar.presets.resolution.scope));
  assert.ok(matchesQuestion("المسجلة", ar.presets.logged.scope));
  assert.equal(matchesQuestion("hours closed", en.presets.logged.question), false);
  assert.ok(matchesQuestion("", ""));
});

test("the people-only empty condition stays available only where the source supports it", () => {
  const property: TConditionProperty = { kind: "person", key: "assignee_id", label: "Assignees" };
  assert.equal(
    operatorsFor(property).some((op) => op.id === "is_empty"),
    false
  );
  property.allowEmpty = true;
  assert.ok(operatorsFor(property).some((op) => op.id === "is_empty"));
  const filter = buildCondition(property, "is_empty", null);
  assert.deepEqual(filter, { assignee_id__isnull: true });
  assert.equal(parseCondition(filter!)?.operatorId, "is_empty");
  assert.deepEqual(questions.unassigned.spec.filters, {
    and: [{ state_group__in: "backlog,unstarted,started,blocked" }, filter],
  });
});

test("document references only store IDs from project docs in the same organization", () => {
  const origin = "https://example.test";
  const project = "11111111-1111-4111-8111-111111111111";
  const page = "22222222-2222-4222-8222-222222222222";
  const path = `/org/projects/${project}/pages/${page}`;
  for (const url of [path, origin + path + "/?view=all#section"])
    assert.equal(documentVariable(url, origin, "org"), `doc:${project}:${page}`);
  for (const url of [
    "https://other.test" + path,
    path + "/x",
    path.replace("/org/", "/wrong/"),
    "about:blank",
    path.replace(page, "missing"),
    "https://[",
  ]) {
    assert.equal(documentVariable(url, origin, "org"), null);
  }
});

test("preset questions follow the calculation and survive presentation changes", () => {
  const draft = { title: "Typical time?", spec: questions.resolution.spec };
  assert.equal(suggestedTitle(draft, { ...draft.spec, source: "time_entries" }), "");
  assert.equal(suggestedTitle(draft, { ...draft.spec, measures: [{ fn: "count" }] }), "");
  assert.equal(suggestedTitle(draft, { ...draft.spec, filters: {} }), "");
  assert.equal(suggestedTitle(draft, { ...draft.spec, sort: "label" }), draft.title);
});

test("portfolio and workload distinguish finished, blocked and overdue items", () => {
  const portfolio = serializeSpec(questions.portfolio.kind, questions.portfolio.spec);
  assert.deepEqual(portfolio.filters, { state_group__in: "backlog,unstarted,started,blocked,completed" });
  assert.equal(portfolio.group_by?.key, "project_id");
  assert.deepEqual(portfolio.measures, [{ fn: "count" }, { fn: "sum", key: "completed_items" }]);
  const workload = serializeSpec(questions.workload.kind, questions.workload.spec);
  assert.deepEqual(workload.filters, { state_group__in: "backlog,unstarted,started,blocked" });
  assert.equal(workload.group_by?.key, "assignees__id");
  assert.deepEqual(workload.measures, [{ fn: "count" }, { fn: "sum", key: "overdue_items" }]);
  assert.deepEqual(questions.due_week.spec.group_by, { key: "target_date", bucket: "week" });
});
