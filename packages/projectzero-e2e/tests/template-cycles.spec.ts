// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, planeCopy, screen, size, space, test } from "./helpers.js";

async function token(page: Page) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
}

test("a cycle draft keeps its own dates and each work item's membership", async ({ visit }, info) => {
  const page = await visit("manager");
  const headers = await token(page);
  const serial = randomUUID().slice(0, 7);
  const name = { en: "Sprint " + serial, ar: "دورة " + serial };
  const created = await page.request.post("/api/pz/templates/", { headers, data: { kind: "cycle", name } });
  expect(created.status(), await created.text()).toBe(201);
  const template = await created.json();
  const path = "/api/pz/templates/" + template.id + "/";
  try {
    await page.goto(space + "/templates/" + template.id + "/");
    const heading = page.locator("#pz-cycle-name");
    await expect(heading).toBeVisible();
    const cycle = page.getByRole("region", { name: copy("templates.kind.cycle"), exact: true });
    const description = cycle.getByLabel(copy("templates.editor.cycle_description"), { exact: true });
    const rule = cycle.locator("fieldset").last().locator('input[dir="ltr"]').last();
    await expect(rule).toHaveValue("{{cycle1.start}} + 13 days");
    if (size(page) === "phone") {
      await expect(heading).toHaveAttribute("aria-readonly", "true");
      await expect(description).not.toBeEditable();
      await screen(page, "cycle-template-reader");
      return;
    }
    await heading.click();
    await expect(heading.locator("[contenteditable=true]")).toBeFocused();
    await page.keyboard.insertText(name[language()]);
    await description.fill(name[language()]);
    await rule.fill("{{cycle1.start}} + 6 days");
    await button(page, "templates.editor.add_item").click();
    await expect(page.locator("#pz-title-1 [contenteditable=true]")).toBeFocused();
    await page.keyboard.insertText(language() === "ar" ? "المراجعة" : "Review");
    const toggle = button(page, "templates.editor.in_cycle");
    await expect(toggle).toHaveAttribute("aria-pressed", "true");
    await toggle.click();
    await expect(toggle).toHaveAttribute("aria-pressed", "false");
    await expect
      .poll(async () => (await (await page.request.get(path)).json()).draft.items?.[0])
      .toMatchObject({ n: 1 });
    const draft = (await (await page.request.get(path)).json()).draft;
    expect(draft.items[0]).not.toHaveProperty("cycle");
    expect(draft.cycles).toEqual([
      { n: 1, name: name[language()], description: name[language()], start: "START", end: "{{cycle1.start}} + 6 days" },
    ]);
    await toggle.click();
    await screen(page, "cycle-template-editor");
    await page.screenshot({ path: info.outputPath("cycle-template-editor.png"), animations: "disabled" });
    await button(page, "templates.editor.publish.action").click();
    await button(page.getByRole("alertdialog"), "templates.editor.publish.action").click();
    await expect.poll(async () => (await (await page.request.get(path)).json()).payload?.items[0].cycle).toBe(1);
  } finally {
    await page.request.delete(path, { headers });
  }
});

test("create Software release in the cycle window, refuse an overlap, save a copy and take releases back", async ({
  visit,
}, info) => {
  test.setTimeout(250_000);
  const page = await visit("admin");
  const headers = await token(page);
  const ar = language() === "ar";
  const phone = size(page) === "phone";
  const example = ar ? "إصدار برمجي" : "Software release";
  const version = randomUUID().slice(0, 6).toUpperCase();
  const projects = "/api/workspaces" + space + "/projects/";
  const created = await page.request.post(projects, {
    headers,
    data: { name: "Launch " + version, identifier: "CY" + version, cycle_view: true },
  });
  expect(created.status(), await created.text()).toBe(201);
  const { id } = await created.json();
  const cycles = space + "/projects/" + id + "/cycles/";
  const runs = new Set<string>();
  let saved: string | undefined;
  try {
    await page.goto(cycles);
    const add = page
      .getByRole("button", {
        name: phone ? planeCopy("common", "add") : planeCopy("project", "project_cycles.add_cycle"),
        exact: true,
      })
      .first();
    const dialog = page.getByRole("dialog").filter({ has: page.locator("#pz-field-version") });
    const plan = dialog.getByRole("region", { name: copy("templates.use.plan") });
    const submit = dialog.locator('button[type="submit"]:visible').last();
    const open = async (release: string) => {
      await add.click();
      await page.getByRole("combobox", { name: copy("templates.from.choose"), exact: true }).click();
      await page.getByRole("option").filter({ hasText: example }).click();
      await page.locator("#pz-field-version").fill(release);
      const show = plan.getByRole("button", { name: copy("templates.use.plan") });
      if (await show.isVisible()) await show.click();
    };
    await open(version);
    await expect(submit).toBeEnabled();
    await expect(submit).toHaveText(ar ? /إنشاء الدورة و[١1][٠0] عناصر عمل/ : "Create the cycle and 10 work items");
    await plan.locator("summary").click();
    await expect(plan.getByRole("region", { name: copy("templates.gantt.title") })).toContainText(version);
    await screen(page, "cycle-template-plan");
    await page.screenshot({ path: info.outputPath("cycle-template-plan.png"), animations: "disabled" });
    const pending = page.waitForResponse((r) => r.url().endsWith("/runs/") && r.request().method() === "POST");
    await submit.click();
    const response = await pending;
    expect(response.status(), await response.text()).toBe(201);
    const run = await response.json();
    const runPath = "/api/pz/template-runs/" + run.id + "/";
    runs.add(runPath);
    const root = run.instances[0].root;
    expect(root).toMatchObject({ kind: "cycle", project_id: id });
    expect(root.name).toContain(version);
    await expect(dialog).toHaveCount(0);
    await expect(page.getByText(root.name, { exact: true }).first()).toBeVisible();
    await open(version + "-next");
    await expect(plan).toContainText(
      ar ? "تتداخل هذه الدورة مع " + root.name : "This cycle would overlap " + root.name
    );
    await expect(submit).toBeDisabled();
    await screen(page, "cycle-template-overlap");
    await page.goto(cycles + "?peekCycle=" + root.id);
    await expect(page.getByRole("link", { name: example, exact: true })).toBeVisible();
    await page.goto(cycles);
    await page.getByText(root.name, { exact: true }).first().hover();
    await page
      .getByRole("button", { name: ar ? "الخيارات" : "Options", exact: true })
      .last()
      .click();
    await page.getByRole("menuitem", { name: copy("templates.save.menu"), exact: true }).click();
    const save = page.getByRole("dialog").filter({ has: button(page, "templates.save.submit") });
    await expect(save.getByRole("list", { name: copy("templates.save.copied_heading"), exact: true })).toContainText(
      ar ? /[١1][٠0] عناصر عمل/ : "10 work items"
    );
    const capture = page.waitForResponse((r) => r.url().endsWith("/api/pz/templates/from/") && r.status() === 201);
    await button(save, "templates.save.submit").click();
    saved = (await (await capture).json()).id;
    await page.goto(space + "/templates/runs/" + run.id + "/");
    await button(page, "templates.run.take_back").click();
    const undo = page.waitForResponse((r) => r.url().endsWith(runPath + "undo/"));
    await button(page.getByRole("dialog", { name: copy("templates.run.ask") }), "templates.run.take_back").click();
    expect((await (await undo).json()).instances[0].state).toBe("undone");
    runs.delete(runPath);
    if (phone) return;
    await page.goto(cycles);
    await open(version);
    await button(dialog, "templates.many.action").click();
    const grid = page.getByRole("grid", { name: copy("templates.many.action") });
    const lines = ["01", "02", "03"]
      .map((month) =>
        [version + "-" + month, "2030-" + month + "-24", "admin-" + language() + "@e2e.example.com"].join("\t")
      )
      .join("\n");
    const first = grid.locator('[data-cell="0-0"]');
    await first.focus();
    await first.evaluate((input, text) => {
      const data = new DataTransfer();
      data.setData("text/plain", text);
      input.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
    }, lines);
    const make = page.getByRole("button", { name: copy("templates.many.create").replace("{rows}", "3"), exact: true });
    await expect(make).toBeEnabled();
    const sent = page.waitForResponse((r) => r.url().endsWith("/runs/") && r.request().method() === "POST");
    await make.click();
    const many = await (await sent).json();
    const manyPath = "/api/pz/template-runs/" + many.id + "/";
    runs.add(manyPath);
    await expect(button(page, "templates.run.take_back")).toBeVisible({ timeout: 80_000 });
    expect(await (await page.request.get(manyPath)).json()).toMatchObject({ done: 3, item_count: 30 });
  } finally {
    await Promise.all([...runs].map((path) => page.request.post(path + "undo/", { headers })));
    if (saved) await page.request.delete("/api/pz/templates/" + saved + "/", { headers });
    await page.request.delete(projects + id + "/", { headers });
  }
});
