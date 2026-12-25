/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

test("edit an outline with variable chips, keyboard moves and an earlier revision", async ({ visit }, info) => {
  const page = await visit("manager");
  const ar = language() === "ar";
  const suffix = randomUUID().slice(0, 7);
  const name = { en: "First week " + suffix, ar: "الأسبوع الأول " + suffix };
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const saved = await page.request.post("/api/pz/templates/", { headers, data: { kind: "work_item", name } });
  expect(saved.status(), await saved.text()).toBe(201);
  const template = await saved.json();
  const url = "/api/pz/templates/" + template.id + "/";
  const read = async () => (await page.request.get(url)).json();
  try {
    const first = await page.request.patch(url, {
      headers,
      data: {
        draft_rev: template.draft_rev,
        draft: {
          ...template.draft,
          variables: [{ key: "employee", type: "text", name: { en: "Employee", ar: "الموظف" } }],
        },
      },
    });
    expect(first.ok(), await first.text()).toBe(true);
    await page.goto(space + "/templates/" + template.id + "/");
    await expect(page.getByRole("heading", { name: name[language()] })).toBeVisible();
    const add = button(page, "templates.editor.add_item");
    if (size(page) === "phone") {
      await expect(add).toHaveCount(0);
      await expect(page.getByText(copy("templates.editor.wider"))).toBeVisible();
      await screen(page, "template-reader");
      return;
    }
    const employee = ar ? "الموظف" : "Employee";
    const title = ar ? "استقبال " : "Welcome ";
    await add.click();
    const firstTitle = page.locator("#pz-title-1 [contenteditable=true]");
    await expect(firstTitle).toBeFocused();
    await page.keyboard.insertText(title + "{{");
    const menu = page.getByRole("menuitem").filter({ hasText: employee });
    await expect(menu).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(firstTitle).toContainText(employee);
    await expect(firstTitle).toBeFocused();
    await page.keyboard.press("Backspace");
    await expect(firstTitle).not.toContainText(employee);
    const row = page.locator("#pz-item-1");
    await button(row, "templates.editor.put_variable").click();
    await menu.click();
    await expect(firstTitle).toContainText(employee);
    await add.click();
    const second = page.locator("#pz-item-2");
    await expect(page.locator("#pz-title-2 [contenteditable=true]")).toBeFocused();
    await page.keyboard.insertText(ar ? "إعداد المكتب" : "Prepare desk");
    await second.focus();
    await page.keyboard.press(ar ? "Alt+ArrowLeft" : "Alt+ArrowRight");
    await expect(second).toHaveAttribute("aria-level", "2");
    await row.focus();
    await page.keyboard.press("Enter");
    const panel = page.locator("#pz-template-panel");
    const description = panel.locator("[contenteditable=true]").first();
    await description.click();
    await page.keyboard.insertText(ar ? "تعريف بالفريق " : "Introduce ");
    await button(panel, "templates.editor.insert_description").click();
    await menu.click();
    await expect(description).toContainText(employee);
    const team = panel.getByRole("textbox", { name: copy("templates.editor.properties.team"), exact: true });
    await team.fill(ar ? "المبيعات" : "Sales");
    await expect.poll(async () => (await read()).draft.items[0]?.team?.name).toBe(await team.inputValue());
    const draft = (await read()).draft;
    expect(draft.items[1].parent).toBe(1);
    expect(draft.items[0].title).toBe(title + "{{employee}}");
    expect(draft.items[0].description_html).toContain("{{employee}}");
    expect(draft.items[0].description_html).not.toContain("data-pz-variable");
    await page.screenshot({ path: info.outputPath("properties.png"), fullPage: true });
    await screen(page, "template-properties");
    await team.press("Escape");
    await expect(panel).toHaveCount(0);
    const publish = async () => {
      await button(page, "templates.editor.publish.action").click();
      await button(page.getByRole("alertdialog"), "templates.editor.publish.action").click();
    };
    await page.locator("#pz-title-2 [contenteditable=true]").focus();
    await page.keyboard.press("Control+a");
    await page.keyboard.press("Backspace");
    await publish();
    const correction = page.locator('header [role="alert"] button').first();
    await expect(correction).toBeVisible();
    await correction.click();
    await expect(panel).toBeVisible();
    await panel.locator("#pz-panel-title").click();
    const corrected = panel.locator("#pz-panel-title [contenteditable=true]");
    await expect(corrected).toBeFocused();
    await page.keyboard.insertText(ar ? "إعداد المكتب" : "Prepare desk");
    await publish();
    await expect.poll(async () => (await read()).version?.number).toBe(1);
    await expect(button(page, "templates.editor.versions.title")).toBeVisible();
    const current = await read();
    const changed = await page.request.patch(url, {
      headers,
      data: { draft_rev: current.draft_rev, draft: current.payload },
    });
    expect(changed.ok(), await changed.text()).toBe(true);
    await add.click();
    await expect(page.getByText(copy("templates.editor.save.stale"))).toBeVisible({ timeout: 15000 });
    expect((await read()).draft.items).toHaveLength(2);
  } finally {
    await page.request.delete(url, { headers });
  }
});
