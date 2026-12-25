// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import type { Locator, Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test, widgetSource } from "./helpers.js";

const dashboards = "/api/pz/dashboards/";
const projects = `/api/workspaces${space}/projects/`;
type Currency = "USD" | "SAR";
type Card = { id: string; spec: { source: string; currency: Currency } };
type BudgetResult = {
  error: unknown;
  total: { count: number; values: (string | number | null)[] };
  groups: { key: string; label: string; values: (string | number | null)[] }[];
  measures: { unit: string }[];
  report_note?: string;
};

const reportResponse = (page: Page, path: string, method: string) =>
  page.waitForResponse(
    (response) => new URL(response.url()).pathname === path && response.request().method() === method
  );

async function writeHeaders(page: Page) {
  const response = await page.request.get("/auth/get-csrf-token/");
  expect(response.ok()).toBe(true);
  const { csrf_token } = (await response.json()) as { csrf_token: string };
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
}

function cardMenu(widget: Locator, title: string) {
  return widget.getByRole("button", {
    name: copy("dashboards.card.menu").replace("{name}", title),
    exact: true,
  });
}

test("budget widgets keep project amounts scoped to the chosen currency and the reader's money access", async ({
  visit,
}, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  const manager = await visit("department");
  const viewer = await visit("viewer");
  const [headers, viewerHeaders] = await Promise.all([writeHeaders(manager), writeHeaders(viewer)]);
  const { id: managerId } = (await (await manager.request.get("/api/users/me/")).json()) as { id: string };
  const { id: viewerId } = (await (await viewer.request.get("/api/users/me/")).json()) as { id: string };
  const directory = await manager.request.get("/api/pz/departments/");
  expect(directory.ok()).toBe(true);
  const { results } = (await directory.json()) as { results: { id: string; code: string }[] };
  const department = results.find(({ code }) => code === "OPS");
  if (!department) throw new Error("Cedar needs the Operations department");

  const suffix = randomUUID().slice(0, 6);
  const reportTitle = (ar ? "متابعة ميزانية " : "Budget review ") + suffix;
  const numberTitle = ar ? "مجموع الميزانية والإنفاق" : "Budget and spending totals";
  const tableTitle = ar ? "الميزانية والإنفاق حسب المشروع" : "Budget and spending by project";
  const usd = { amount: "12347.89", expense: "2468.13", spent: "2528.13", currency: "USD" } as const;
  const sar = { amount: "97531.24", expense: "1479.82", spent: "1479.82", currency: "SAR" } as const;
  const cleanup: string[] = [];
  let reportUrl: string | undefined;
  const post = async <T>(url: string, data: object) => {
    const response = await manager.request.post(url, { headers, data });
    expect(response.status(), url + " " + (await response.text())).toBe(201);
    return (await response.json()) as T;
  };
  const setUpProject = async (financial: typeof usd | typeof sar) => {
    const { currency, amount, expense } = financial;
    const name = (ar ? "مشروع الميزانية " : "Budget fixture ") + currency + " " + suffix;
    const identifier = `${currency}${suffix.toUpperCase()}`;
    const { id } = await post<{ id: string }>(projects, {
      name,
      identifier,
      department: department.id,
      is_time_tracking_enabled: currency === "USD",
    });
    const projectUrl = projects + id + "/";
    cleanup.push(projectUrl);
    const place = { project: id };
    const grants = await manager.request.get("/api/pz/grants/", { params: { place: JSON.stringify(place) } });
    expect(grants.ok()).toBe(true);
    const { roles } = (await grants.json()) as { roles: { key: string; id: string }[] };
    const reader = roles.find(({ key }) => key === "reader");
    if (!reader) throw new Error("Cedar needs the project reader role");
    await post("/api/pz/grants/", { place, role: reader.id, audience: [{ kind: "person", id: viewerId }] });
    expect((await viewer.request.get(projectUrl)).ok()).toBe(true);

    const budget = `/api/pz/projects/${id}/budget/`;
    expect((await viewer.request.get(budget)).status()).toBe(404);
    const saved = await manager.request.put(budget, { headers, data: { amount, currency } });
    expect(saved.ok(), await saved.text()).toBe(true);
    const settings = (await saved.json()) as { today: string };
    expect(settings).toMatchObject({ amount, currency, can_manage: true });
    const today = Date.parse(settings.today);
    const day = (daysAgo: number) => new Date(today - daysAgo * 86_400_000).toISOString().slice(0, 10);
    await post(budget + "expenses/", { amount: expense, currency, spent_on: day(1), note: "Budget fixture " + suffix });
    if (currency === "USD") {
      await post(budget + "rates/", { amount: "40.00", currency, user_id: managerId, starts_on: day(1) });
      const { id: item } = await post<{ id: string }>(projectUrl + "issues/", { name });
      await post(`/api/pz/items/${item}/time/`, { entry_date: day(1), minutes: 90 });
      await post(`/api/pz/items/${item}/time/`, { entry_date: day(2), minutes: 30 });
      const priced = await manager.request.get(budget);
      expect(priced.ok()).toBe(true);
      expect(await priced.json()).toMatchObject({ labor_total: "60.00", unpriced_entries: 1 });
    }
    return { id, identifier, name };
  };

  try {
    const usdProject = await setUpProject(usd);
    const sarProject = await setUpProject(sar);
    const { id: report } = await post<{ id: string }>(dashboards, { name: { en: reportTitle, ar: reportTitle } });
    reportUrl = dashboards + report + "/";
    const reportPage = `${space}/dashboards/${report}/`;
    const filters = { project_id__in: `${usdProject.id},${sarProject.id}` };
    const spec = {
      source: "project_budgets",
      currency: "USD",
      filters,
      measures: [
        { fn: "sum", key: "budget_amount" },
        { fn: "sum", key: "spent_amount" },
      ],
    };
    const number = await post<Card>(reportUrl + "cards/", {
      title: numberTitle,
      kind: "number",
      spec,
      layout: { x: 0, y: 0, w: 6, h: 4 },
    });
    const table = await post<Card>(reportUrl + "cards/", {
      title: tableTitle,
      kind: "table",
      spec: { ...spec, group_by: { key: "project_id" } },
      layout: { x: 0, y: 4, w: 12, h: 6 },
    });
    const numberUrl = reportUrl + "cards/" + number.id + "/";
    const tableUrl = reportUrl + "cards/" + table.id + "/";
    const budgetNote = ar
      ? /يستثني الإنفاق سجلات الوقت التي لا سعر للساعة فيها/
      : /Spending excludes time entries without an hourly rate/;
    const money = (amount: string, currency: Currency) =>
      new Intl.NumberFormat(language(), {
        style: "currency",
        currency,
        currencyDisplay: ar ? "code" : "symbol",
        numberingSystem: "latn",
      }).format(Number(amount));
    const [total, grouped] = await Promise.all([
      reportResponse(manager, numberUrl + "data/", "POST"),
      reportResponse(manager, tableUrl + "data/", "POST"),
      manager.goto(reportPage),
    ]);
    expect(total.ok()).toBe(true);
    expect(grouped.ok()).toBe(true);
    const figures = (await total.json()) as BudgetResult;
    expect(figures).toMatchObject({
      error: null,
      total: { values: [usd.amount, usd.spent], count: 1 },
      measures: [{ unit: "USD" }, { unit: "USD" }],
      report_note: expect.stringMatching(budgetNote),
    });
    expect((await grouped.json()) as BudgetResult).toMatchObject({
      error: null,
      groups: [{ key: usdProject.id, label: usdProject.name, values: [usd.amount, usd.spent] }],
    });
    const numberWidget = manager.getByRole("region", { name: numberTitle, exact: true });
    const tableWidget = manager.getByRole("region", { name: tableTitle, exact: true });
    await expect(numberWidget.getByText(money(usd.amount, "USD"), { exact: true })).toBeVisible();
    await expect(numberWidget.getByText(money(usd.spent, "USD"), { exact: true })).toBeVisible();
    await expect(numberWidget.getByText(budgetNote)).toBeVisible();
    const projectRow = tableWidget.getByRole("row").filter({ hasText: usdProject.name });
    await expect(projectRow).toContainText(money(usd.amount, "USD"));
    await expect(projectRow).toContainText(money(usd.spent, "USD"));
    await expect(tableWidget.getByText(sarProject.name, { exact: true })).toHaveCount(0);
    await screen(manager, "dashboard-budget");
    await manager.screenshot({ path: info.outputPath("dashboard-budget.png"), animations: "disabled" });

    const [drilled] = await Promise.all([
      reportResponse(manager, tableUrl + "items/", "POST"),
      projectRow.getByRole("button", { name: usdProject.name, exact: true }).click(),
    ]);
    expect(drilled.ok()).toBe(true);
    expect(drilled.request().postDataJSON()).toMatchObject({ group: { key: usdProject.id } });
    const details = (await drilled.json()) as {
      error: unknown;
      results: { budget_amount: string; spent_amount: string }[];
    };
    expect(details).toMatchObject({
      error: null,
      results: [
        {
          kind: "project_budget",
          project_id: usdProject.id,
          project_identifier: usdProject.identifier,
          name: usdProject.name,
          currency: "USD",
          unpriced_entries: 1,
        },
      ],
    });
    expect(Number(details.results[0].budget_amount)).toBe(Number(usd.amount));
    expect(Number(details.results[0].spent_amount)).toBe(Number(usd.spent));
    const drill = manager.getByRole("dialog", { name: tableTitle, exact: true });
    await expect(drill.getByText(usdProject.identifier, { exact: true })).toBeVisible();
    await manager.keyboard.press("Escape");
    await expect(drill).toBeHidden();

    await cardMenu(tableWidget, tableTitle).click();
    const [download] = await Promise.all([
      manager.waitForEvent("download"),
      manager.getByRole("menuitem", { name: copy("dashboards.card.download_csv"), exact: true }).click(),
    ]);
    expect(download.suggestedFilename()).toMatch(/\.csv$/i);
    const exported = await readFile(await download.path(), "utf8");
    expect(exported).toContain("(USD)");
    expect(exported).toContain(`${usdProject.name},${usd.amount},${usd.spent}`);
    expect(exported).not.toContain(sarProject.name);
    expect(exported).not.toContain(sar.amount);

    await button(manager, "dashboards.page.edit").first().click();
    async function changeCurrency(before: Currency, after: Currency) {
      await cardMenu(numberWidget, numberTitle).click();
      await manager.getByRole("menuitem", { name: copy("dashboards.editor.edit_widget"), exact: true }).click();
      const editor = manager.locator("[data-card-editor]");
      await expect(widgetSource(editor, "project_budgets")).toBeVisible();
      const currency = editor.getByLabel(copy("field-settings.currency"), { exact: true });
      await expect(currency).toContainText(before);
      await currency.click();
      await manager.getByRole("combobox", { name: ar ? "بحث" : "Search", exact: true }).fill(after);
      await manager.getByRole("option", { name: new RegExp(`^${after} · `) }).click();
      await expect(currency).toContainText(after);
      const [saved] = await Promise.all([
        reportResponse(manager, numberUrl, "PATCH"),
        button(editor, "dashboards.editor.save").click(),
      ]);
      expect(saved.ok(), await saved.text()).toBe(true);
      expect(((await saved.json()) as Card).spec).toMatchObject({ source: "project_budgets", currency: after });
      await expect(editor).toBeHidden();
    }
    await changeCurrency("USD", "SAR");
    await expect(numberWidget.getByText(money(sar.amount, "SAR"), { exact: true })).toBeVisible();
    await expect(numberWidget.getByText(money(sar.spent, "SAR"), { exact: true })).toBeVisible();
    await expect(numberWidget.getByText(money(usd.amount, "USD"), { exact: true })).toHaveCount(0);
    await expect(numberWidget.getByText(budgetNote)).toHaveCount(0);
    await changeCurrency("SAR", "USD");
    await button(manager, "dashboards.page.done").click();
    await expect(numberWidget.getByText(money(usd.amount, "USD"), { exact: true })).toBeVisible();

    const shared = await manager.request.patch(reportUrl, {
      headers,
      data: { sharing: { view: [{ kind: "person", id: viewerId }], edit: [] } },
    });
    expect(shared.ok(), await shared.text()).toBe(true);
    const [viewerNumber, viewerTable] = await Promise.all([
      reportResponse(viewer, numberUrl + "data/", "POST"),
      reportResponse(viewer, tableUrl + "data/", "POST"),
      viewer.goto(reportPage),
    ]);
    await expect(viewer.getByRole("region", { name: numberTitle, exact: true })).toContainText(
      copy("dashboards.nothing.project_budgets")
    );
    await expect(viewer.getByRole("region", { name: tableTitle, exact: true })).toContainText(
      copy("dashboards.nothing.project_budgets")
    );
    for (const result of await Promise.all([viewerNumber.json(), viewerTable.json()])) {
      expect(result).toMatchObject({ error: null, groups: [], total: { count: 0, values: [null, null] } });
      expect((result as BudgetResult).report_note).toBeUndefined();
    }
    const viewerDrill = await viewer.request.post(tableUrl + "items/", {
      headers: viewerHeaders,
      data: { group: { key: usdProject.id } },
    });
    expect(viewerDrill.ok()).toBe(true);
    expect(await viewerDrill.json()).toMatchObject({ error: null, results: [] });
    const viewerCsv = await viewer.request.get(tableUrl + "data.csv");
    expect(viewerCsv.ok()).toBe(true);
    const viewerExport = await viewerCsv.text();
    for (const label of [usdProject.name, sarProject.name, usd.amount, usd.spent, sar.amount, sar.spent]) {
      expect(viewerExport).not.toContain(label);
    }
    await screen(viewer, "dashboard-budget-shared-reader");
    await viewer.screenshot({ path: info.outputPath("dashboard-budget-shared-reader.png"), animations: "disabled" });
  } finally {
    try {
      if (reportUrl) expect((await manager.request.delete(reportUrl, { headers })).status()).toBe(204);
    } finally {
      const removed = await Promise.all(cleanup.map((url) => manager.request.delete(url, { headers })));
      expect(
        removed.every((response) => response.status() === 204),
        "Delete the disposable budget projects"
      ).toBe(true);
    }
  }
});
