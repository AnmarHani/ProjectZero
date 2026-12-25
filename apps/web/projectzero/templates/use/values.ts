// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPlan, TPlannedItem, TVariable } from "../../services/template.service";
import type { TItem } from "../draft";
import { filled, startValues } from "../variables";

type Values = Record<string, unknown>;

export const defaults = (variables: TVariable[], userId?: string) => startValues(variables, userId);

/** Drop retired questions and empty answers. False, zero and exact monetary text are meaningful. */
export function toBody(variables: TVariable[], values: Values): Values {
  const keys = new Set(variables.map((variable) => variable.key));
  return Object.fromEntries(
    Object.entries(filled(values)).filter(
      ([key, value]) => keys.has(key) && !(typeof value === "string" && !value.trim())
    )
  );
}

export function previewKey(userId: string, templateId: string) {
  return `pz-template-preview:${userId}:${templateId}`;
}

/** A changed variable type invalidates the old example. Never accept nested objects from storage. */
export function restoreExamples(variables: TVariable[], saved: string | null): Values {
  if (!saved) return {};
  try {
    const parsed = JSON.parse(saved);
    const result: Values = {};
    for (const variable of variables) {
      const entry = parsed?.[variable.key];
      if (entry?.type !== variable.type || !["string", "boolean", "number"].includes(typeof entry.value)) continue;
      result[variable.key] = entry.value;
    }
    return result;
  } catch {
    return {};
  }
}

export function storeExamples(variables: TVariable[], examples: Values): string {
  const data = toBody(variables, examples);
  return JSON.stringify(
    Object.fromEntries(
      variables.filter((v) => Object.hasOwn(data, v.key)).map((v) => [v.key, { type: v.type, value: data[v.key] }])
    )
  );
}

export function missingLabels(plan: TPlan): number {
  const names = new Set<string>();
  for (const row of plan.left_out) if (/^item:\d+\.labels$/.test(row.at)) names.add(row.what.trim().toLowerCase());
  for (const row of plan.items)
    for (const label of row.labels) if (label.create) names.add(label.name.trim().toLowerCase());
  return names.size;
}

export function missingAnswers(variables: TVariable[], values: Values) {
  const given = toBody(variables, values);
  return new Map(
    variables.filter((v) => !v.required && v.default == null && !Object.hasOwn(given, v.key)).map((v) => [v.key, v])
  );
}

export function emptyInputs(item: TPlannedItem, source: TItem | undefined, empty: Map<string, TVariable>) {
  const people = source?.assignees ?? [];
  const who = !item.assignees.length && people.find((person) => "var" in person && empty.has(person.var));
  const when = [item.start ? null : source?.start, item.due ? null : source?.due]
    .flatMap((rule) => (typeof rule === "string" ? Array.from(rule.matchAll(/\{\{\s*([a-z][a-z0-9_]*)\s*\}\}/g)) : []))
    .map((match) => empty.get(match[1]))
    .find((v) => v?.type === "date");
  return { person: who && "var" in who ? empty.get(who.var) : undefined, date: when };
}
