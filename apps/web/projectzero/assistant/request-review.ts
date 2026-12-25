// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TAnswers } from "../components/forms/types";
import { validateAnswers } from "../components/forms/validate";
import { formAfter } from "../components/request-types/conditions";
import type { TRow } from "./confirm";

/** Validate with exactly the rules used by the request form. A partial draft is still useful. */
export function requestFields(row: TRow) {
  const type = row.action.request_type;
  const fields = { ...row.action.fields, ...row.changes };
  const title = String(fields.title ?? "");
  const answers = (fields.answers ?? {}) as TAnswers;
  const shown = type && formAfter(type.form, answers);
  const errors = shown ? validateAnswers(shown.form, answers) : {};
  const missing = Object.keys(errors);
  if (!title.trim() || title.length > 255) missing.unshift("title");
  const steps = type?.steps.map((step) => ({ ...step, isSkipped: !shown!.meets(step.only_when) })) ?? [];
  return { type, form: shown?.form, steps, title, answers, errors, missing };
}

/** Only an incomplete form can unlock a disabled Send. Never override a permission refusal. */
export function reviewRequests(rows: TRow[]): TRow[] {
  const draft = rows.find(({ action }) => action.kind === "request.draft");
  if (!draft) return rows;
  const withdrawn = ["type_closed", "request_changed", "not_found", "no_right"].includes(draft.result?.code ?? "");
  const { type, missing } = requestFields(draft);
  return rows.map((row) => {
    const { action } = row;
    if (withdrawn && action.kind === "request.send")
      return { ...row, checked: false, action: { ...action, can_run: false, why_not: null } };
    if (action.kind !== "request.send") return row;
    const allowed = action.can_run || action.why_not === "answers_missing";
    if (!allowed) return row;
    const ready = !!type && draft.action.can_run && action.after.includes(draft.action.n) && missing.length === 0;
    return {
      ...row,
      checked: ready && row.checked,
      action: { ...action, can_run: ready, missing_answers: missing, why_not: ready ? null : "answers_missing" },
    };
  });
}
