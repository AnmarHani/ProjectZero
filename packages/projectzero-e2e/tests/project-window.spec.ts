// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

const library = "/api/pz/templates/";
type Template = { id: string; name: { label: string }; counts: { items: number; modules: number } };

async function showSidebar(page: Page) {
  const sidebar = page.locator("#main-sidebar");
  if ((await sidebar.getAttribute("aria-hidden")) === "true")
    await page.locator('#main-sidebar ~ main button[aria-controls="main-sidebar"]').first().press("Enter");
  return sidebar;
}

test("New project keeps Plane fields, catches a taken code, creates Client project and compares the saved copy before undo", async ({
  visit,
}, info) => {
  const arabic = language() === "ar";
  test.skip(info.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(230_000);
  const page = await visit("department");
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const { results: departments } = await (await page.request.get("/api/pz/departments/")).json();
  const ops = departments.find((one: { code: string }) => one.code === "OPS");
  const { results } = await (await page.request.get(library + "?origin=examples&kind=project")).json();
  const example: Template = results.find(
    (one: Template) => one.name.label === (arabic ? "مشروع عميل" : "Client project")
  );
  expect(example).toBeTruthy();
  const serial = randomUUID().slice(0, 6).toUpperCase();
  const customer = (arabic ? "الواحة " : "Oasis ") + serial;
  const name = (arabic ? "تسليم " : "Delivery for ") + customer;
  const description = (arabic ? "مرحلة الاختبار " : "Pilot phase ") + serial;
  const code = "PW" + serial;
  const path = library + example.id + "/";
  const dialog = page
    .getByRole("dialog")
    .filter({ has: page.locator("input#identifier") })
    .last();
  const projectName = dialog.locator("input#name");
  const identifier = dialog.locator("input#identifier");
  const summary = dialog.locator("textarea#description");
  const chip = (chosen: boolean) =>
    dialog.getByRole("combobox", {
      name: chosen
        ? copy("templates.from.chosen").replace("{name}", example.name.label)
        : copy("templates.from.choose"),
      exact: true,
    });
  const choose = async () => {
    await chip(false).click();
    await page.getByPlaceholder(copy("templates.search")).last().fill(example.name.label);
    await page.getByRole("option").filter({ hasText: example.name.label }).click();
    await expect(chip(true)).toBeVisible();
  };
  const remove = dialog.getByRole("button", {
    name: copy("templates.from.remove").replace("{name}", example.name.label),
  });
  const client = dialog.locator("#pz-field-client");
  const create = dialog.locator('button[type="submit"][form]');
  const controls = async () => {
    await expect(projectName).toHaveValue(name);
    await expect(identifier).toHaveValue("ORC");
    await expect(summary).toHaveValue(description);
  };
  let runId = "";
  let saved = "";
  try {
    const sidebar = await showSidebar(page);
    const add = sidebar.locator('[data-add-place="' + ops.id + '"]');
    if (info.project.use.hasTouch) await add.tap();
    else {
      await sidebar.getByRole("link", { name: ops.name.label, exact: true }).hover();
      await add.click();
    }
    await page.getByRole("menu").getByText(copy("places.add.project.label"), { exact: true }).click();
    await choose();
    await dialog.getByRole("combobox", { name: copy("templates.project_window.kind"), exact: true }).click();
    await page.getByRole("option", { name: copy("templates.project_window.list"), exact: true }).click();
    await identifier.fill(code);
    await client.fill(customer);
    await expect(projectName).toHaveValue(customer);
    await expect(summary).toHaveValue(new RegExp(customer));
    await expect(dialog).toContainText(copy("templates.use.left_out"));
    await expect(create).toBeEnabled();
    await projectName.clear();
    await expect(create).toBeDisabled();
    await remove.click();
    await projectName.fill(name);
    await identifier.fill("ORC");
    await summary.fill(description);
    await choose();
    await controls();
    await remove.click();
    await controls();
    await choose();
    const warning = page.waitForResponse(
      (reply) =>
        reply.url().endsWith(path + "preview/") && reply.request().postDataJSON().rows[0].values.client === customer
    );
    await client.fill(customer);
    const { plan: conflict } = await (await warning).json();
    const taken = conflict.problems.find((problem: { code: string }) => problem.code === "code_taken");
    expect(taken).toBeTruthy();
    await expect(dialog).toContainText(taken.message);
    await expect(create).toBeDisabled();
    const ready = page.waitForResponse(
      (reply) =>
        reply.url().endsWith(path + "preview/") && reply.request().postDataJSON().rows[0].project.identifier === code
    );
    await identifier.fill(code);
    const preview = await ready;
    const { plan } = await preview.json();
    expect(plan.ok).toBe(true);
    expect(plan.project).toMatchObject({ name, identifier: code, description, kind: "project" });
    expect(plan.items).toHaveLength(example.counts.items);
    expect(plan.modules).toHaveLength(example.counts.modules);
    expect(preview.request().postDataJSON().target).toMatchObject({ department: ops.id, kind: "project" });
    expect(preview.request().postDataJSON().rows[0].project.cover_image_asset).toBeUndefined();
    await expect(dialog.getByRole("region", { name: copy("templates.use.plan") })).toContainText(name);
    await expect(create).toBeEnabled();
    await screen(page, "project-template-preview");
    const posted = page.waitForResponse((reply) => reply.url().endsWith(path + "runs/"), { timeout: 40000 });
    await create.click();
    const result = await posted;
    expect([201, 202], await result.text()).toContain(result.status());
    runId = (await result.json()).id;
    const overrides = result.request().postDataJSON().rows[0].project;
    expect(overrides).toMatchObject({ name, description, identifier: code, logo_props: { in_use: "emoji" } });
    expect(overrides.cover_image_asset).toMatch(/^[a-f0-9-]{36}$/);
    await expect(page).toHaveURL(/\/projects\/[a-f0-9-]+\/issues\/?$/, { timeout: 80000 });
    const runPath = "/api/pz/template-runs/" + runId + "/";
    const run = await (await page.request.get(runPath)).json();
    const project = run.instances[0].root.id;
    expect(page.url()).toContain("/projects/" + project + "/issues");
    expect(run.item_count).toBe(plan.counts.items);
    const actual = await (await page.request.get("/api/workspaces" + space + "/projects/" + project + "/")).json();
    expect(actual).toMatchObject({ name, identifier: code, description });
    expect(actual.cover_image_url).toContain(overrides.cover_image_asset);
    await page.goto(space + "/settings/projects/" + project + "/");
    const made = page.getByRole("link", { name: example.name.label, exact: true });
    await expect(made).toHaveAttribute("href", new RegExp("/templates/" + example.id));
    await page.goto(space + "/projects/" + project + "/issues/");
    const row = (await showSidebar(page)).locator('[id="' + project + '"]');
    const trigger = row.locator('button[aria-haspopup="menu"]');
    if (info.project.use.hasTouch) await trigger.tap();
    else {
      await row.hover();
      await trigger.click();
    }
    await page.getByRole("menu").getByText(copy("templates.save.menu"), { exact: true }).click();
    const save = page.getByRole("dialog").filter({ hasText: name }).last();
    const included = save.getByRole("list", { name: copy("templates.save.copied_heading"), exact: true });
    await expect(included).toContainText(copy("templates.save.copied.project"));
    await expect(
      save.getByRole("list", { name: copy("templates.save.not_copied_heading"), exact: true })
    ).toBeVisible();
    await screen(page, "project-template-compare");
    const copied = page.waitForResponse(
      (reply) => reply.url().endsWith(library + "from/") && reply.request().method() === "POST"
    );
    await button(save, "templates.save.submit").click();
    const post = await copied;
    expect(post.status(), await post.text()).toBe(201);
    saved = (await post.json()).id;
    const { payload } = await (await page.request.get(library + saved + "/")).json();
    expect(payload.items).toHaveLength(plan.items.length);
    expect(payload.modules).toHaveLength(plan.modules.length);
    expect(payload.project.labels).toHaveLength(plan.project.labels.length);
    expect(payload.project.views).toHaveLength(plan.project.views.length);
    await page.goto(space + "/templates/runs/" + runId + "/");
    await button(page, "templates.run.take_back").click();
    const undo = page.waitForResponse((reply) => reply.url().endsWith(runPath + "undo/"));
    await button(page.getByRole("dialog", { name: copy("templates.run.ask") }), "templates.run.take_back").click();
    const undone = await (await undo).json();
    expect(undone.instances[0].state).toBe("undone");
    runId = "";
  } finally {
    if (saved) await page.request.delete(library + saved + "/", { headers });
    if (runId) await page.request.post("/api/pz/template-runs/" + runId + "/undo/", { headers });
  }
});
