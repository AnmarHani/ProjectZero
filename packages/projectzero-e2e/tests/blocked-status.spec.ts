// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Route } from "@playwright/test";
import { copy, expect, language, planeCopy, screen, space, test } from "./helpers.js";

const projects = `/api/workspaces${space}/projects/`;
type State = { id: string; group: string };

test("Blocked appears with a distinct icon and label when the project offers a blocked state", async ({
  visit,
}, info) => {
  test.skip(info.project.use.hasTouch === true);
  const page = await visit("manager");
  const browserErrors: string[] = [];
  page.on("pageerror", (error) => browserErrors.push(error.stack ?? error.message));
  page.on("console", (message) => {
    if (message.type() === "error") browserErrors.push(message.text());
  });
  const locale = language();
  const common = (key: string) => planeCopy("common", `common.${key}`);
  const label = copy("filters.state_group.blocked");
  const list = (await (await page.request.get(projects)).json()) as { id: string; identifier: string }[];
  const project = list.find(({ identifier }) => identifier === "ORC");
  if (!project) throw new Error("Cedar needs the Orchard project");
  const base = `${projects}${project.id}/`;
  const issues = base + "issues/";
  const preferencesPath = base + "user-properties/";
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const { display_filters, display_properties, rich_filters } = (await (
    await page.request.get(preferencesPath)
  ).json()) as Record<string, unknown>;
  const states = (await (await page.request.get(base + "states/")).json()) as State[];
  const started = states.find(({ group }) => group === "started");
  const blocked = states.find(({ group }) => group === "blocked");
  if (!started || !blocked) throw new Error("Orchard needs the states In progress and Blocked");
  const date = new Date((await page.evaluate(() => new Date().toLocaleDateString("sv-SE").slice(0, 7))) + "-10T12:00Z");
  date.setUTCDate(10 + ((8 - date.getUTCDay()) % 7));
  const day = date.toISOString().slice(0, 10);
  const name = "Waiting for supplier " + randomUUID().slice(0, 8);
  const created = await page.request.post(issues, {
    headers,
    data: { name, state_id: started.id, start_date: day, target_date: day },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: string };

  // Another status set may do without a Blocked status. The project looks like that until the first check is done.
  const statesPaths = new Set([base + "states/", `/api/workspaces${space}/states/`]);
  const withoutBlocked = async (route: Route) => {
    const response = await route.fetch();
    const rows = (await response.json()) as State[];
    await route.fulfill({ response, json: rows.filter(({ group }) => group !== "blocked") });
  };
  const isStates = (url: URL) => statesPaths.has(url.pathname);
  await page.route(isStates, withoutBlocked);

  const tabs = page.getByRole("tablist", { name: common("layout"), exact: true });
  const selectLayout = async (layout: "list" | "kanban" | "spreadsheet" | "calendar") => {
    const tab = tabs.getByRole("tab", { name: planeCopy("work-item", `issue.layouts.title.${layout}`), exact: true });
    await expect(async () => {
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true", { timeout: 2000 });
    }).toPass({ timeout: 12_000 });
  };
  const groupByState = async () => {
    await page.getByRole("button", { name: common("display"), exact: true }).click();
    await page.getByRole("menuitem", { name: new RegExp(common("group_by")) }).hover();
    await page.getByRole("menuitemradio", { name: common("state_groups"), exact: true }).click();
    // The nested menu consumes the first Escape and leaves Display open.
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("menu", { name: common("display"), exact: true })).toBeHidden();
  };
  const openGroupFilter = async () => {
    await page.getByRole("combobox", { name: common("filters"), exact: true }).click();
    await page.getByRole("option", { name: common("state_group"), exact: true }).click();
  };
  const row = () =>
    page
      .locator('[class~="group/list-block"], [class~="group/kanban-block"], tr')
      .filter({ has: page.getByText(name, { exact: true }) })
      .filter({ visible: true });
  const url = `${space}/projects/${project.id}/issues/`;
  try {
    await page.emulateMedia({ colorScheme: locale === "ar" ? "dark" : "light" });
    await page.goto(url);
    await selectLayout("list");
    await groupByState();
    await expect(row()).toBeVisible();
    await expect(page.getByText(label, { exact: true })).toHaveCount(0);
    await openGroupFilter();
    await expect(page.getByRole("option", { name: common("done"), exact: true })).toBeVisible();
    await expect(page.getByRole("option", { name: label, exact: true })).toHaveCount(0);

    const moved = await page.request.patch(issues + id + "/", { headers, data: { state_id: blocked.id } });
    expect(moved.ok(), await moved.text()).toBe(true);
    await page.unroute(isStates, withoutBlocked);
    await page.reload();
    await selectLayout("list");
    const state = row().getByRole("button", { name: new RegExp(`${common("state")}.*${label}`) });
    await expect(state).toBeVisible();
    await state.click();
    await expect(page.getByRole("option", { name: label, exact: true })).toBeVisible();
    await page.keyboard.press("Escape");
    await openGroupFilter();
    await expect(page.getByRole("option", { name: label, exact: true })).toBeVisible();
    await page.keyboard.press("Escape");
    await screen(page, "blocked-status-list");

    await selectLayout("kanban");
    await groupByState();
    await expect(row()).toBeVisible();
    await expect(page.getByText(label, { exact: true }).first()).toBeVisible();

    await selectLayout("spreadsheet");
    await expect(page.getByRole("row").filter({ has: page.getByText(name, { exact: true }) })).toContainText(label);

    await selectLayout("calendar");
    const event = page.locator(`[id="issue-${id}"]`).filter({ visible: true });
    await expect(event.getByRole("img", { name: label, exact: true })).toBeVisible();
    await expect(event.getByText(name, { exact: true })).toBeVisible();
    await screen(page, "blocked-status-calendar");
  } finally {
    if (browserErrors.length)
      await info.attach("browser-errors", { body: browserErrors.join("\n"), contentType: "text/plain" });
    await Promise.all([
      page.request.delete(issues + id + "/", { headers }),
      page.request.patch(preferencesPath, { headers, data: { display_filters, display_properties, rich_filters } }),
    ]);
  }
});
