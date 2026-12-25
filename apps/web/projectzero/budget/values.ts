// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { problemOf } from "../components/forms/validate";
import type { TBudgetChange, TExpense, TProjectBudget, TRate } from "../services/budget.service";

export type TEdit = { kind: "budget" } | { kind: "expense"; entry?: TExpense } | { kind: "rate"; entry?: TRate };

export const budgetAccess = (permissions: string[] = []) => {
  const read = permissions.includes("project.read") && permissions.includes("project.money.read");
  return { read, manage: read && permissions.includes("project.money.manage") };
};

export const fixedCurrency = (budget: TProjectBudget) => !!(budget.expenses.length || budget.rates.length);

export const amountText = (text: string) =>
  text.replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15)).replace("٫", ".");

export function latestRate(budget: TProjectBudget, user: string) {
  return budget.rates.reduce(
    (last, rate) => (rate.user_id === user && rate.starts_on > last ? rate.starts_on : last),
    ""
  );
}

/** Price today's work for a first rate. Subsequent defaults avoid repricing time logged today. */
export function suggestedStart(budget: TProjectBudget, person: string): string {
  const last = latestRate(budget, person);
  if (!last) return budget.today;
  const after = new Date(last > budget.today ? last : budget.today);
  after.setUTCDate(after.getUTCDate() + 1);
  return after.toISOString().slice(0, 10);
}

type Draft = { amount: string; currency: string; note: string; day: string; person: string };

/** Money stays decimal text from the keyboard through to the server. Dates are days in the organization's time zone. */
export function changeFor(budget: TProjectBudget, edit: TEdit, draft: Draft): TBudgetChange | string {
  const amount = amountText(draft.amount.trim());
  const currency = draft.currency;
  if (currency !== budget.currency && (edit.kind !== "budget" || fixedCurrency(budget))) return "currency_locked";
  if (problemOf({ type: "money", required: true, config: { currency } }, amount) || amount.startsWith("-")) {
    return "invalid_amount";
  }
  if (edit.kind === "budget") return { kind: "budget", data: { amount, currency } };
  if (edit.kind === "expense") {
    if (!/[1-9]/.test(amount)) return "positive";
    if (!draft.day || draft.day > budget.today) return "expense_date";
    return {
      kind: "expense",
      id: edit.entry?.id,
      data: { amount, currency, spent_on: draft.day, note: draft.note.trim() },
    };
  }
  const user_id = edit.entry?.user_id ?? draft.person;
  const starts_on = edit.entry?.starts_on ?? draft.day;
  if (!user_id) return "choose_person";
  const last = latestRate(budget, user_id);
  if (edit.entry) {
    if (starts_on <= budget.today) return "rate_fixed";
  } else if (!starts_on || (last && (starts_on < budget.today || starts_on <= last))) return "rate_date";
  return { kind: "rate", id: edit.entry?.id, data: { amount, currency, user_id, starts_on } };
}
