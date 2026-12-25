// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

const editor = "templates.project_editor.";

test("project templates keep their settings, memberships, filters and bilingual names across publishing", async ({
  visit,
}, info) => {
  const page = await visit("admin");
  const ar = language() === "ar";
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const serial = randomUUID().slice(0, 7);
  const name = { en: "New client " + serial, ar: "عميل جديد " + serial };
  const created = await page.request.post("/api/pz/templates/", { headers, data: { kind: "project", name } });
  expect(created.status(), await created.text()).toBe(201);
  const template = await created.json();
  const url = "/api/pz/templates/" + template.id + "/";
  const read = async () => (await page.request.get(url)).json();
  const cycleName = ar ? "الإطلاق" : "Launch";
  const moduleName = ar ? "التسليم" : "Delivery";
  const viewName = ar ? "الأولويات" : "Priorities";
  const view = { name: viewName, filters: { priority: ["urgent", "high"] }, display_filters: { layout: "list" } };
  try {
    const saved = await page.request.patch(url, {
      headers,
      data: {
        draft_rev: template.draft_rev,
        draft: {
          ...template.draft,
          project: {
            name: name[language()],
            kind: "project",
            views: [view],
            features: { views: true },
            labels: [{ name: "Client", name_ar: "العميل" }],
          },
          items: [{ n: 1, title: ar ? "الاتفاق على الموعد" : "Agree on the date", labels: [{ name: "Client" }] }],
        },
      },
    });
    expect(saved.status(), await saved.text()).toBe(200);
    await page.goto(space + "/templates/" + template.id + "/");
    const tabs = page.getByRole("tablist", { name: copy(editor + "heading") });
    const tab = async (key: string) => {
      const trigger = tabs.getByRole("tab", { name: copy(editor + "tabs." + key), exact: true });
      await trigger.click();
      await expect(trigger).toHaveAttribute("aria-selected", "true");
    };
    await expect(tabs.getByRole("tab")).toHaveCount(7);
    const section = page.locator("#pz-project-tab");
    await tab("views");
    await expect(section).toContainText(copy("filters.priority.urgent"));
    const viewInput = section.getByRole("textbox", { name: copy(editor + "view_name") });
    await expect(viewInput).toHaveValue(viewName);
    if (size(page) === "phone") {
      await expect(viewInput).not.toBeEditable();
      await tab("labels");
      await expect(button(section, editor + "add.labels")).toHaveCount(0);
      await expect(section.getByLabel(copy("common.name.ar"), { exact: true })).toHaveValue("العميل");
      await tab("settings");
      await expect(section.locator("#pz-project-name")).toHaveAttribute("aria-readonly", "true");
      await expect(section.getByRole("switch").first()).toBeDisabled();
      await screen(page, "project-template-reader");
      return;
    }
    await viewInput.fill(viewName + " " + serial);
    await tab("settings");
    const set = section.getByRole("textbox", { name: copy(editor + "status_set"), exact: true });
    await set.fill(ar ? "التسليم" : "Delivery");
    const scale = section.getByRole("combobox", { name: copy(editor + "scale"), exact: true });
    await scale.click();
    await page.getByRole("option", { name: copy(editor + "points"), exact: true }).click();
    const kind = section.getByRole("combobox", { name: copy(editor + "kind"), exact: true });
    await kind.click();
    await page.getByRole("option", { name: copy(editor + "list"), exact: true }).click();
    await expect(section.getByText(copy(editor + "list_hint"))).toBeVisible();
    await expect(section.getByRole("switch", { name: copy(editor + "feature.cycles") })).toBeDisabled();
    await kind.click();
    await page.getByRole("option", { name: copy("templates.kind.project"), exact: true }).click();
    await screen(page, "project-template-settings");
    await tab("labels");
    await section.getByLabel(copy("common.name.en"), { exact: true }).fill("Customer");
    await tab("states");
    await button(section, editor + "add.states").click();
    await section.getByLabel(copy("common.name.en"), { exact: true }).fill("Ready");
    await section.getByLabel(copy("common.name.ar"), { exact: true }).fill("جاهز");
    await expect(section.getByRole("checkbox", { name: copy(editor + "default") })).toBeChecked();
    const add = async (part: "cycles" | "modules", id: string, title: string) => {
      await tab(part);
      await button(section, editor + "add." + part).click();
      const field = section.locator("#pz-" + id + "-name-1");
      await field.click();
      await expect(field.locator("[contenteditable=true]")).toBeFocused();
      await page.keyboard.insertText(title);
    };
    await add("modules", "module", moduleName);
    await add("cycles", "cycle", cycleName);
    await tab("items");
    const row = page.locator("#pz-item-1");
    await expect(row).toContainText("Customer");
    const membership = (key: string, label: string) =>
      row.getByRole("button", { name: copy(editor + key).replace("{name}", label), exact: true });
    await membership("choose_cycle", copy("templates.kind.cycle")).click();
    await page.getByRole("menuitem", { name: cycleName, exact: true }).click();
    await membership("choose_modules", copy(editor + "tabs.modules")).click();
    await page.getByRole("menuitemcheckbox", { name: moduleName, exact: true }).click();
    if (await page.locator('[role="menu"][data-open]').isVisible()) await page.keyboard.press("Escape");
    await expect(row).toContainText(moduleName);
    await expect(row).toContainText(cycleName);
    await page.screenshot({ path: info.outputPath("project-outline.png"), animations: "disabled" });
    await tab("cycles");
    await expect(section.getByText(copy(editor + "used"))).toBeVisible();
    await tab("items");
    await button(page, "templates.editor.publish.action").click();
    await button(page.getByRole("alertdialog"), "templates.editor.publish.action").click();
    await expect.poll(async () => (await read()).version?.number).toBe(1);
    const { payload } = await read();
    expect(payload.items[0]).toMatchObject({ cycle: 1, modules: [1], labels: [{ name: "Customer" }] });
    expect(payload.project).toMatchObject({
      states: [{ name: "Ready", name_ar: "جاهز", default: true }],
      labels: [{ name: "Customer", name_ar: "العميل" }],
      views: [{ ...view, name: viewName + " " + serial }],
      features: { modules: true, cycles: true, views: true },
      status_set: { name: ar ? "التسليم" : "Delivery" },
      estimate: { type: "points" },
    });
  } finally {
    await page.request.delete(url, { headers });
  }
});
