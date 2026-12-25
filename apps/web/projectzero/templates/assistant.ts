// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPayload, TTemplate, TVariable } from "../services/template.service";

export type TemplateHints = { title?: string | null; values?: Record<string, string> | null };

export function templateNames(suggestion: string) {
  const name = suggestion.trim();
  return /\p{Script=Arabic}/u.test(name) ? { en: "", ar: name } : { en: name, ar: "" };
}

export function availableTemplate(template: TTemplate) {
  return template.kind === "work_item" && !!template.version && template.can.use && !template.hidden;
}

/** A lost or refused destination must never silently send work to a different project. */
export function destination(ids: string[], proposed?: string | null) {
  if (proposed) return ids.includes(proposed) ? proposed : null;
  return ids.length === 1 ? ids[0] : null;
}

function answer(variable: TVariable, value: string) {
  switch (variable.type) {
    case "text":
    case "long_text":
      return value;
    case "number":
      return Number.isFinite(Number(value)) ? Number(value) : undefined;
    case "yes_no":
      if (/^(yes|true|نعم)$/i.test(value)) return true;
      if (/^(no|false|لا)$/i.test(value)) return false;
      break;
    case "date":
      if (
        /^\d{4}-\d\d-\d\d$/.test(value) &&
        !isNaN(Date.parse(value)) &&
        new Date(value).toISOString().startsWith(value)
      )
        return value;
      break;
  }
  // People, money and choices use the normal, typed picker.
  return undefined;
}

/** Resolve only a single explicit title slot. The server has no general title override for a template run. */
function titleSlot(payload: TPayload) {
  const roots = (payload.items ?? []).filter(
    (item): item is { title: string } =>
      !!item &&
      typeof item === "object" &&
      !("parent" in item && item.parent != null) &&
      "title" in item &&
      typeof item.title === "string"
  );
  if (roots.length !== 1) return;
  const slot = /^\s*\{\{\s*([^{}\s]+)\s*\}\}\s*$/.exec(roots[0].title)?.[1];
  return payload.variables.find((v) => v.key === slot && v.type === "text");
}

export function suggestedAnswers(payload: TPayload, hints: TemplateHints) {
  const values = new Map<string, string | number | boolean>();
  let skipped = false;
  for (const [label, raw] of Object.entries(hints.values ?? {})) {
    const matches = payload.variables.filter((v) =>
      [v.key, v.name.en, v.name.ar].some((name) => name && name.toLowerCase() === label.trim().toLowerCase())
    );
    const value = matches.length === 1 && raw.trim() ? answer(matches[0], raw.trim()) : undefined;
    if (value === undefined || values.has(matches[0].key)) skipped = true;
    else values.set(matches[0].key, value);
  }
  const title = hints.title?.trim();
  if (title) {
    const slot = titleSlot(payload);
    if (!slot || values.has(slot.key)) skipped = true;
    else values.set(slot.key, title);
  }
  return { values: Object.fromEntries(values), skipped };
}
