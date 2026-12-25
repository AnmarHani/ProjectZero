// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Locator, Page } from "@playwright/test";
import {
  askQuestion,
  button,
  copy,
  describeDashboard,
  expect,
  language,
  screen,
  space,
  test,
  widgetSource,
} from "./helpers.js";

const dashboards = "/api/pz/dashboards/";
const route = `${space}/dashboards/`;
type Widget = { kind: string; title: string };
type Dashboard = { id: string; name: { label: string }; cards: Widget[] };

function post(page: Page, path: string) {
  return page.waitForResponse(
    (response) => response.request().method() === "POST" && new URL(response.url()).pathname === path
  );
}

async function mine(page: Page) {
  const response = await page.request.get(dashboards + "?tab=mine");
  expect(response.ok()).toBe(true);
  const { results } = (await response.json()) as { results: Pick<Dashboard, "id">[] };
  return new Set(results.map((row) => row.id));
}

async function details(page: Page, id: string) {
  const response = await page.request.get(dashboards + id + "/");
  expect(response.ok()).toBe(true);
  return (await response.json()) as Dashboard;
}

async function removeDashboard(page: Page, id: string) {
  const csrf = await page.request.get("/auth/get-csrf-token/");
  expect(csrf.ok()).toBe(true);
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const response = await page.request.delete(dashboards + id + "/", {
    headers: { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin },
  });
  expect(response.status()).toBe(204);
}

async function generate(
  page: Page,
  dialog: Locator,
  prompt: string,
  mode: "dashboard" | "widget",
  dashboardId?: string
) {
  await dialog.getByRole("textbox", { name: copy("dashboards.ai.prompt") }).fill(prompt);
  const numberPreview = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname === dashboards + "preview/" &&
      response.request().postDataJSON()?.kind === "number"
  );
  const [result, preview] = await Promise.all([
    post(page, dashboards + "ai-draft/"),
    numberPreview,
    button(dialog, "dashboards.ai.generate").press("Enter"),
  ]);
  expect(result.ok()).toBe(true);
  expect(result.request().postDataJSON()).toMatchObject({
    prompt,
    mode,
    ...(dashboardId && { dashboard_id: dashboardId }),
  });
  expect(preview.ok()).toBe(true);
  const data = (await preview.json()) as { error: unknown; total: { values: number[] } };
  expect(data.error).toBeNull();
  expect(data.total.values).toEqual([expect.any(Number)]);
  return (await result.json()) as { title: string; widgets: Widget[] };
}

function label(en: string, ar: string) {
  return language() === "ar" ? ar : en;
}

test("AI dashboard and widget previews are editable and save only on confirmation", async ({ visit }, testInfo) => {
  const page = await visit("manager");
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto(route);
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const before = await mine(page);
  const trigger = button(page, "dashboards.new").first();
  await describeDashboard(page);
  const dialog = page.getByRole("dialog", { name: copy("dashboards.ai.build") });
  await expect(dialog).toBeVisible();
  await screen(page, "ai-dashboard-prompt-dark");
  await page.screenshot({ path: testInfo.outputPath("ai-dashboard-prompt-dark.png"), animations: "disabled" });
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
  expect(await mine(page)).toEqual(before);
  await describeDashboard(page);

  let id: string | undefined;
  try {
    const draft = await generate(
      page,
      dialog,
      label("Draft an operations dashboard", "أنشئ لوحة لمتابعة العمل"),
      "dashboard"
    );
    expect(draft.widgets).toHaveLength(2);
    expect(new Set(draft.widgets.map((widget) => widget.kind))).toEqual(new Set(["bar", "number"]));
    const rows = dialog.locator("[data-draft-widget]");
    await expect(rows).toHaveCount(2);
    const title = label("Operations", "متابعة العمل") + " " + randomUUID().slice(0, 8);
    const widgetTitle = label("Open work count", "عدد عناصر العمل");
    const name = dialog.getByRole("textbox", { name: copy("dashboards.ai.name"), exact: true });
    await expect(name).toHaveValue(draft.title);
    await name.fill(title);
    const count = rows
      .nth(draft.widgets.findIndex((widget) => widget.kind === "number"))
      .getByRole("textbox", { name: copy("dashboards.ai.title"), exact: true });
    await count.fill(widgetTitle);
    const bar = rows.nth(draft.widgets.findIndex((widget) => widget.kind === "bar"));
    await button(bar, "dashboards.ai.remove").press("Enter");
    await expect(rows).toHaveCount(1);
    expect(await mine(page)).toEqual(before);
    await screen(page, "ai-dashboard-preview-dark");
    await page.screenshot({ path: testInfo.outputPath("ai-dashboard-preview-dark.png"), animations: "disabled" });

    const [created] = await Promise.all([post(page, dashboards), button(dialog, "dashboards.ai.save").press("Enter")]);
    expect(created.status()).toBe(201);
    id = ((await created.json()) as Dashboard).id;
    await expect(page).toHaveURL((url) => url.pathname === route + id + "/");
    await expect(page.getByText(widgetTitle, { exact: true })).toBeVisible();
    const saved = await details(page, id);
    expect(saved.name.label).toBe(title);
    expect(saved.cards).toMatchObject([{ title: widgetTitle, kind: "number" }]);

    const addTrigger = button(page, "dashboards.ai.describe");
    await expect(addTrigger).toHaveCount(0);
    await button(page, "dashboards.page.edit").press("Enter");
    await addTrigger.press("Enter");
    const widgetDialog = page.getByRole("dialog", { name: copy("dashboards.ai.add") });
    const widgetDraft = await generate(
      page,
      widgetDialog,
      label("Draft one work item widget", "أنشئ أداة واحدة لعناصر العمل"),
      "widget",
      id
    );
    expect(widgetDraft.widgets.map((widget) => widget.kind)).toEqual(["number"]);
    expect((await details(page, id)).cards).toEqual(saved.cards);
    await screen(page, "ai-widget-preview-dark");
    await page.screenshot({ path: testInfo.outputPath("ai-widget-preview-dark.png"), animations: "disabled" });
    const [added] = await Promise.all([
      post(page, dashboards + id + "/cards/"),
      button(widgetDialog, "dashboards.ai.append").press("Enter"),
    ]);
    expect(added.status()).toBe(201);
    await expect(widgetDialog).toBeHidden();
    const cards = (await details(page, id)).cards;
    expect(cards).toHaveLength(2);
    expect(new Set(cards.map((card) => card.title))).toEqual(new Set([widgetTitle, widgetDraft.widgets[0].title]));
  } finally {
    if (id) await removeDashboard(page, id);
  }
});

test("approval report questions open the approval-step source and save their deadline filter", async ({ visit }) => {
  const page = await visit("manager");
  const csrf = await page.request.get("/auth/get-csrf-token/");
  expect(csrf.ok()).toBe(true);
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const title = "Service reports " + randomUUID().slice(0, 8);
  const setup = await page.request.post(dashboards, {
    headers: { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin },
    data: { name: { en: title } },
  });
  expect(setup.status()).toBe(201);
  const { id } = (await setup.json()) as Dashboard;
  try {
    await page.goto(route + id + "/");
    await button(page, "dashboards.page.edit").first().click();
    const question = copy("dashboards.presets.approval_deadlines.question");
    const editor = await askQuestion(page, "approval_deadlines");
    await expect(widgetSource(editor, "approval_steps")).toBeVisible();
    await expect(editor.getByText(copy("dashboards.editor.approval_steps_hint"), { exact: true })).toBeVisible();
    const [added] = await Promise.all([
      post(page, dashboards + id + "/cards/"),
      button(editor, "dashboards.editor.save").click(),
    ]);
    expect(added.status()).toBe(201);
    expect(added.request().postDataJSON()).toMatchObject({
      kind: "table",
      spec: {
        source: "approval_steps",
        filters: { approval_target_state__in: "at_risk,late" },
        group_by: { key: "approval_target_state" },
      },
    });
    await expect(editor).toBeHidden();
    await expect(page.getByText(question, { exact: true })).toBeVisible();
  } finally {
    await removeDashboard(page, id);
  }
});
