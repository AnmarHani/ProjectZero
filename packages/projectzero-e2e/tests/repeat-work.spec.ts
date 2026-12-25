// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, headersFor, language, pickDay, screen, space, test } from "./helpers.js";

const base = "/api/pz/template-schedules/";
const library = space + "/templates/";
const projects = "/api/workspaces" + space + "/projects/";

async function activity(page: Page) {
  const data: { id: string; name: string; identifier: string }[] = await (await page.request.get(projects)).json();
  return data.find(({ identifier }) => identifier === "ORC")!;
}

const selected = () => test.info().project.name === (language() === "ar" ? "chromium-phone-ar" : "chromium-desktop");
const tab = (page: Page, name: string) =>
  page.getByRole("tab", { name: copy("templates.origin." + name), exact: true });
const row = (page: Page, id: string) => page.locator('[data-schedule="' + id + '"]');
const menuItem = (page: Page, name: string) =>
  page.getByRole("menuitem", { name: copy("templates.repeat." + name), exact: true });
const created = (page: Page) =>
  page.waitForResponse((reply) => reply.url().endsWith(base) && reply.request().method() === "POST");
const future = () => {
  const now = new Date();
  return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 25)).toISOString().slice(0, 10);
};

test("preview monthly work, pause and resume, run it once and take over with fresh answers", async ({ visit }) => {
  test.skip(!selected());
  test.setTimeout(210000);
  const page = await visit("manager");
  const headers = await headersFor(page);
  const project = await activity(page);
  const name = (language() === "ar" ? "الإقفال الشهري " : "Monthly closing ") + randomUUID().slice(0, 7);
  const response = await page.request.post("/api/pz/templates/", {
    headers,
    data: { kind: "work_item", name: { en: name, ar: name } },
  });
  expect(response.status(), await response.text()).toBe(201);
  const draft = await response.json();
  const path = "/api/pz/templates/" + draft.id + "/";
  let id = "";
  let run = "";
  let takeover = "";
  try {
    const prepared = await page.request.patch(path, {
      headers,
      data: {
        draft_rev: draft.draft_rev,
        draft: {
          ...draft.draft,
          variables: [{ key: "task", type: "text", name: { en: "Task", ar: "المهمة" }, required: true }],
          items: [{ n: 1, title: "{{task}}", start: "START", due: "START + 2" }],
        },
      },
    });
    expect(prepared.status(), await prepared.text()).toBe(200);
    const publish = await page.request.post(path + "publish/", { headers });
    expect(publish.status(), await publish.text()).toBe(201);
    const shared = await page.request.put(path + "sharing/", {
      headers,
      data: { audience: [], places: [{ kind: "project", id: project.id }] },
    });
    expect(shared.status(), await shared.text()).toBe(200);

    await page.goto(library);
    await tab(page, "mine").click();
    await page.getByRole("searchbox", { name: copy("templates.search") }).fill(name);
    await page.getByRole("button", { name: copy("templates.more").replace("{name}", name), exact: true }).click();
    await menuItem(page, "menu").click();
    const dialog = page.getByRole("dialog").filter({ hasText: name });
    await dialog.getByText(copy("templates.repeat.choose_project"), { exact: true }).click();
    await page.getByText(project.name, { exact: true }).filter({ visible: true }).last().click();
    // What is still missing is said at its field, not as a failure.
    await expect(dialog.getByRole("status")).toHaveText(copy("templates.repeat.first_waits"));
    const start = dialog.getByRole("button", { name: new RegExp("^" + copy("templates.repeat.start")) });
    await pickDay(page, start, future());
    await dialog.getByLabel(copy("templates.repeat.ahead")).fill("3");
    const create = button(dialog, "templates.repeat.create");
    await expect(create).toBeDisabled();
    await dialog.locator("#pz-field-task").fill(name);
    await expect(create).toBeEnabled();
    await expect(dialog.getByRole("list", { name: copy("templates.use.plan") })).toContainText(name);
    await screen(page, "repeat-first-occurrence");
    const saved = created(page);
    await create.click();
    const result = await saved;
    expect(result.status(), await result.text()).toBe(201);
    const schedule = await result.json();
    id = schedule.id;
    expect(schedule).toMatchObject({
      repeat: { unit: "month", every: 1, day: 25 },
      ahead_days: 3,
      next_start_on: future(),
    });
    await expect(dialog).toHaveCount(0);
    await page.goto(space + "/automations/repeating/");
    const item = row(page, id);
    await expect(item).toContainText(name);
    const toggle = item.getByRole("switch");
    await toggle.click();
    await expect(toggle).not.toBeChecked();
    await toggle.click();
    await expect(toggle).toBeChecked();
    await page.goto(space + "/automations/repeating/?project=" + project.id);
    await expect(item).toBeVisible();
    await item.getByRole("button", { name: copy("templates.more").replace("{name}", name) }).click();
    const ran = page.waitForResponse((reply) => reply.url().endsWith(base + id + "/run-now/"));
    await menuItem(page, "run_now").click();
    const resultRun = await ran;
    expect(resultRun.status(), await resultRun.text()).toBe(200);
    const next = await resultRun.json();
    run = next.last_run.id;
    expect(next.next_start_on).not.toBe(future());
    await expect(item.locator('a[href*="/templates/runs/' + run + '"]')).toBeVisible();
    await page.goto(space + "/automations/repeating/");
    await expect(page.getByText(copy("templates.repeat.mine"), { exact: true })).toBeVisible();
    await expect(item).toBeVisible();

    const member = await visit("member");
    const other = await member.request.post(base, {
      headers: await headersFor(member),
      data: {
        template: draft.id,
        project: project.id,
        repeat: { unit: "month", every: 1 },
        start_on: future(),
        state: "paused",
        values: { task: { value: "private answer" } },
      },
    });
    expect(other.status(), await other.text()).toBe(201);
    takeover = (await other.json()).id;
    await page.goto(space + "/automations/repeating/?project=" + project.id);
    const managed = row(page, takeover);
    await button(managed, "templates.repeat.take_over").click();
    await expect(dialog.locator("#pz-field-task")).toHaveValue("");
    await expect(dialog).not.toContainText("private answer");
    await dialog.locator("#pz-field-task").fill(name);
    await button(dialog, "templates.repeat.take_over").click();
    await expect(dialog).toHaveCount(0);
    await expect(managed.getByRole("switch")).toBeChecked();
    const read = await page.request.get(base + takeover + "/");
    expect(await read.json()).toMatchObject({ mine: true, state: "on", values: { task: { value: name } } });
  } finally {
    if (run) await page.request.post("/api/pz/template-runs/" + run + "/undo/", { headers });
    if (takeover) await page.request.delete(base + takeover + "/", { headers });
    if (id) await page.request.delete(base + id + "/", { headers });
    await page.request.delete(path, { headers });
  }
});

test("repeat from Properties saves one private template, only on confirmation", async ({ visit }) => {
  test.skip(!selected());
  test.setTimeout(170000);
  const page = await visit("manager");
  const headers = await headersFor(page);
  const project = await activity(page);
  const name = (language() === "ar" ? "تقرير شهري " : "Monthly report ") + randomUUID().slice(0, 7);
  const issues = projects + project.id + "/issues/";
  const createdItem = await page.request.post(issues, { headers, data: { name } });
  expect(createdItem.status(), await createdItem.text()).toBe(201);
  const issue = await createdItem.json();
  const templates = async (origin: string) =>
    (await (await page.request.get("/api/pz/templates/?origin=" + origin + "&q=" + encodeURIComponent(name))).json())
      .results;
  let id = "";
  try {
    await page.goto(space + "/browse/ORC-" + issue.sequence_id + "/");
    await page
      .getByRole("button", {
        name: copy("templates.repeat.title") + " · " + copy("templates.repeat.never"),
        exact: true,
      })
      .click();
    const dialog = page.getByRole("dialog", { name: copy("templates.repeat.new_title") });
    await expect(dialog).toContainText(copy("templates.repeat.private_copy"));
    await dialog.getByRole("radio", { name: copy("templates.repeat.how_after") }).click();
    await dialog.getByRole("spinbutton", { name: copy("templates.repeat.after_days"), exact: true }).fill("5");
    const create = button(dialog, "templates.repeat.create");
    await expect(create).toBeEnabled();
    expect(await templates("repeating")).toHaveLength(0);
    const request = created(page);
    await create.click();
    const added = await request;
    expect(added.status(), await added.text()).toBe(201);
    const schedule = await added.json();
    id = schedule.id;
    expect(schedule).toMatchObject({
      work_item: issue.id,
      last_root_id: issue.id,
      next_start_on: null,
      after_done_days: 5,
    });
    expect(await templates("mine")).toHaveLength(0);
    expect(await templates("repeating")).toHaveLength(1);
    await page.goto(space + "/automations/repeating/?project=" + project.id);
    const item = row(page, id);
    await expect(item).toContainText(name);
    await item.getByRole("button", { name: copy("templates.more").replace("{name}", name) }).click();
    await menuItem(page, "stop").click();
    await button(page.getByRole("alertdialog"), "templates.repeat.stop").click();
    await expect(item).toHaveCount(0);
    expect(await templates("repeating")).toHaveLength(0);
    id = "";
  } finally {
    if (id) await page.request.delete(base + id + "/", { headers });
    await page.request.delete(issues + issue.id + "/", { headers });
  }
});
