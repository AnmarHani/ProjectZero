// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import en from "@/projectzero/i18n/en/dashboards.json";
import ar from "@/projectzero/i18n/ar/dashboards.json";
import { answer, looksFor, QUESTION_KEYS, questionOf, sourcesOf, withLook } from "./questions";
import { emptySpec, problems, serializeSpec } from "./spec";

test("every question gives a widget that can be saved, whatever stood there before", () => {
  const before = [
    {},
    emptySpec("number", "requests"),
    emptySpec("line", "time_entries"),
    emptySpec("bar", "approval_steps"),
    emptySpec("table", "availability"),
    { text: "A note" },
  ];
  for (const question of QUESTION_KEYS) {
    assert.ok(en.editor.questions[question] && ar.editor.questions[question]);
    for (const spec of before) {
      const { kind, spec: next } = answer(question, spec);
      assert.deepEqual(problems(kind, serializeSpec(kind, next)), [], question);
      assert.equal(questionOf(kind, next), question);
      for (const look of looksFor(question)) {
        assert.ok(
          (en.display.look as Record<string, string>)[look.display ?? look.kind] || looksFor(question).length < 2
        );
        assert.deepEqual(problems(look.kind, serializeSpec(look.kind, withLook(look, next))), [], look.kind);
      }
    }
    const [{ kind }] = looksFor(question);
    if (question !== "text")
      for (const source of sourcesOf(question, kind))
        assert.deepEqual(
          problems(kind, serializeSpec(kind, answer(question, { source }).spec)).filter(
            ({ path }) => path !== "spec.currency"
          ),
          []
        );
  }
});

test("another question keeps the conditions, and asks for what is late only once", () => {
  const filters = { priority__in: "high" };
  const late = answer("late", { ...emptySpec("bar"), filters });
  assert.deepEqual(late.spec.filters, {
    and: [{ state_group__in: "backlog,unstarted,started,blocked" }, { target_date__relative: "before_today" }, filters],
  });
  assert.deepEqual(answer("late", late.spec).spec.filters, late.spec.filters);
  assert.equal(answer("how_many", late.spec).spec.filters, late.spec.filters);
});

test("who has the most is asked of people, and how something changes of a date", () => {
  assert.deepEqual(answer("most", {}).spec.group_by, { key: "assignees__id", bucket: null });
  assert.deepEqual(answer("most", { source: "time_entries" }).spec.group_by, { key: "user_id", bucket: null });
  assert.equal(answer("changes", emptySpec("bar")).spec.group_by?.bucket, "week");
  assert.deepEqual(answer("splits", emptySpec("line")).spec.group_by, { key: "state__group", bucket: null });
});
