// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TProjectBudget, TRate } from "../services/budget.service";
import { budgetAccess, changeFor, fixedCurrency, latestRate, suggestedStart } from "./values";

const today = "2026-05-18";
const budget: TProjectBudget = {
  can_manage: true,
  today,
  currency: "SAR",
  amount: "500.00",
  spent: "0.00",
  remaining: "500.00",
  expense_total: "0.00",
  labor_total: "0.00",
  unpriced_entries: 0,
  rates: [],
  expenses: [],
  people: [{ id: "s", display_name: "Sara" }],
};
const draft = { amount: "١٢٣٫٤٥", currency: "SAR", person: "s", day: today, note: "  Train  " };
const rate: TRate = { id: "r", user_id: "s", display_name: "Sara", starts_on: "2026-05-01", amount: "75.00" };

test("project administration alone never discloses money or grants editing", () => {
  const none = { read: false, manage: false };
  assert.deepEqual(budgetAccess(), none);
  assert.deepEqual(budgetAccess(["project.money.read"]), none);
  assert.deepEqual(budgetAccess(["project.read", "project.manage", "project.money.manage"]), none);
  const reader = ["project.read", "project.money.read"];
  assert.deepEqual(budgetAccess(reader), { read: true, manage: false });
  assert.deepEqual(budgetAccess([...reader, "project.money.manage"]), { read: true, manage: true });
});

test("amounts retain all digits, including Arabic input, and follow the selected currency", () => {
  const save = (amount: string, currency: string) =>
    changeFor(budget, { kind: "budget" }, { ...draft, amount, currency });
  assert.deepEqual(save("٩٩٩٩٩٩٩٩٩٩٩٩٩٩٫۹۸۷", "KWD"), {
    kind: "budget",
    data: { amount: "99999999999999.987", currency: "KWD" },
  });
  assert.deepEqual(save("0", "JPY"), { kind: "budget", data: { amount: "0", currency: "JPY" } });
  for (const text of ["100000000000000", "1.234", "-1", "0,00", "", "1e4"])
    assert.equal(save(text, "SAR"), "invalid_amount");
  assert.equal(save("1.1", "JPY"), "invalid_amount");
});

test("recording either kind of cost fixes the currency and expenses must be positive and dated", () => {
  const entry = { id: "e", amount: "125.25", note: "Train", spent_on: today };
  const charged = { ...budget, expenses: [entry] };
  assert.equal(fixedCurrency(budget), false);
  for (const paid of [charged, { ...budget, rates: [rate] }])
    assert.equal(changeFor(paid, { kind: "budget" }, { ...draft, currency: "USD" }), "currency_locked");
  assert.equal(changeFor(budget, { kind: "expense" }, { ...draft, amount: "٠٫٠٠" }), "positive");
  assert.equal(changeFor(budget, { kind: "expense" }, { ...draft, day: "2026-05-19" }), "expense_date");
  assert.deepEqual(changeFor(charged, { kind: "expense", entry }, draft), {
    kind: "expense",
    id: "e",
    data: { amount: "123.45", currency: "SAR", spent_on: today, note: "Train" },
  });
});

test("the first rate can cover earlier work; later rates start after the last one for that person", () => {
  const earlier = { ...draft, day: "2026-05-03" };
  const rates = { ...budget, rates: [rate] };
  assert.equal(changeFor(rates, { kind: "rate" }, { ...draft, person: "" }), "choose_person");
  assert.deepEqual(changeFor(budget, { kind: "rate" }, earlier), {
    kind: "rate",
    id: undefined,
    data: { amount: "123.45", currency: "SAR", user_id: "s", starts_on: earlier.day },
  });
  assert.equal(changeFor(rates, { kind: "rate" }, earlier), "rate_date");
  const scheduled = {
    ...budget,
    rates: [{ ...rate, starts_on: "2026-06-01" }, rate, { ...rate, user_id: "o", starts_on: "2026-07-01" }],
  };
  assert.equal(latestRate(scheduled, "s"), "2026-06-01");
  assert.equal(changeFor(scheduled, { kind: "rate" }, draft), "rate_date");
  assert.equal(typeof changeFor(scheduled, { kind: "rate" }, { ...draft, day: "2026-06-02" }), "object");
});

test("an edit may only change a future rate amount, preserving its person and date", () => {
  for (const starts_on of ["2026-05-01", today])
    assert.equal(changeFor(budget, { kind: "rate", entry: { ...rate, starts_on } }, draft), "rate_fixed");
  const future = { ...rate, starts_on: "2026-06-01" };
  assert.deepEqual(
    changeFor({ ...budget, rates: [future] }, { kind: "rate", entry: future }, { ...draft, person: "o", day: today }),
    {
      kind: "rate",
      id: "r",
      data: { amount: "123.45", currency: "SAR", user_id: "s", starts_on: "2026-06-01" },
    }
  );
});

test("new rates suggest a safe day in the project calendar, including across year boundaries", () => {
  const future = { ...rate, starts_on: "2026-12-31" };
  assert.equal(suggestedStart(budget, "s"), today);
  assert.equal(suggestedStart({ ...budget, rates: [rate] }, "s"), "2026-05-19");
  assert.equal(suggestedStart({ ...budget, rates: [future] }, "s"), "2027-01-01");
  assert.equal(suggestedStart({ ...budget, rates: [future] }, "o"), today);
});
