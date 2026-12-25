// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TFieldConfig, TFieldType, TItemValues } from "@/projectzero/fields/types";
import { asked, daysOf, holds } from "./conditions";
import type { TCalendar } from "./conditions";

type TShared = {
  calendar: TCalendar;
  questions: Record<string, { type: TFieldType; options?: string[]; config?: TFieldConfig }>;
  holds: [string, TConditionTree | null, TItemValues, boolean][];
  asked: [
    string,
    { key: string; only_when?: TConditionTree; questions: [string, TConditionTree?][] }[],
    TItemValues,
    string[],
  ][];
};

// The server is tested with the same file.
const shared = JSON.parse(
  readFileSync(new URL("../../../../api/projectzero/tests/conditions.json", import.meta.url), "utf8")
) as TShared;
const { calendar } = shared;

const question = (key: string, only_when?: TConditionTree) => {
  const { options = [], ...rest } = shared.questions[key];
  // The ID of an option is not its key.
  return { ...rest, key, field_id: key, only_when, options: options.map((one) => ({ key: one, id: `id-${one}` })) };
};

const withIds = (answers: TItemValues): TItemValues =>
  Object.fromEntries(
    Object.entries(answers).map(([key, value]) => {
      const { options } = shared.questions[key] ?? {};
      if (!options) return [key, value];
      return [key, Array.isArray(value) ? value.map((one) => `id-${String(one)}`) : `id-${String(value)}`];
    })
  );

const knownOf = (answers: TItemValues) =>
  new Map(
    Object.entries(answers).flatMap(([key, value]) =>
      key.startsWith("@") ? [[key, new Set(value as string[])] as const] : []
    )
  );

for (const [about, tree, answers, expected] of shared.holds)
  test(`holds: ${about}`, () => {
    const sections = [{ questions: Object.keys(shared.questions).map((key) => question(key)) }];
    const found = asked(sections, withIds(answers), calendar, knownOf(answers));
    assert.equal(holds(tree, found.answers, calendar), expected);
  });

for (const [about, sections, answers, expected] of shared.asked)
  test(`asked: ${about}`, () => {
    const form = sections.map((section) => ({
      only_when: section.only_when,
      questions: section.questions.map(([key, only_when]) => question(key, only_when)),
    }));
    const shown = asked(form, withIds(answers), calendar).sections.flatMap(({ questions }) => questions);
    assert.deepEqual(
      shown.map(({ key }) => key),
      expected
    );
  });

test("a month that is shorter ends earlier", () => {
  const at = (today: string) => ({ ...calendar, today });
  assert.deepEqual(daysOf("past:1:m", at("2026-03-31")), ["2026-02-28", "2026-03-31"]);
  assert.deepEqual(daysOf("next:1:m", at("2026-12-31")), ["2026-12-31", "2027-01-31"]);
  assert.deepEqual(daysOf("this:q", at("2026-12-31")), ["2026-10-01", "2026-12-31"]);
  assert.equal(daysOf("soon", at("2026-12-31")), null);
});
