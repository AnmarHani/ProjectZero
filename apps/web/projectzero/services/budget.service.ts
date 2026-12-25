// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "./pz-api.service";

export type TExpense = { id: string; amount: string; spent_on: string; note: string };
export type TRate = { id: string; amount: string; user_id: string; display_name: string; starts_on: string };

export type TProjectBudget = {
  can_manage: boolean;
  today: string;
  currency: string;
  amount: string | null;
  spent: string;
  remaining: string | null;
  expense_total: string;
  labor_total: string;
  unpriced_entries: number;
  expenses: TExpense[];
  rates: TRate[];
  people: { id: string; display_name: string }[];
};

type TAmount = { currency: string; amount: string };
export type TBudgetChange =
  | { kind: "budget"; data: TAmount }
  | { kind: "expense"; id?: string; data: TAmount & Pick<TExpense, "spent_on" | "note"> }
  | { kind: "rate"; id?: string; data: TAmount & Pick<TRate, "user_id" | "starts_on"> };

/** What an hour on the requests of a department costs. No amount where nobody set one. */
export type TDepartmentRate = { amount: string | null; currency: string };

const base = (project: string) => `/projects/${project}/budget/`;

class BudgetService extends PzApiService {
  load = (project: string) => this.call<TProjectBudget>("get", base(project));

  save(project: string, change: TBudgetChange) {
    if (change.kind === "budget") return this.call<TProjectBudget>("put", base(project), change.data);
    const path = base(project) + (change.kind === "expense" ? "expenses/" : "rates/");
    return change.id
      ? this.call<TProjectBudget>("put", path + change.id + "/", change.data)
      : this.call<TProjectBudget>("post", path, change.data);
  }

  departmentRate = (id: string) => this.call<TDepartmentRate>("get", `/departments/${id}/rate/`);
  setDepartmentRate = (id: string, rate: TDepartmentRate) =>
    this.call<TDepartmentRate>("put", `/departments/${id}/rate/`, rate);
}

export const budgetService = new BudgetService();
