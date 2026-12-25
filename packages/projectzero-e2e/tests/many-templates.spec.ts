// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, newWorkItem, screen, size, space, test } from "./helpers.js";

async function token(page: Page) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
}

test("paste a sheet, correct individual cells and take back only unchanged work", async ({ visit }, info) => {
  test.setTimeout(230_000);
  const page = await visit("manager");
  const ar = language() === "ar";
  const projects = "/api/workspaces" + space + "/projects/";
  const list = (await (await page.request.get(projects)).json()) as { id: string; identifier: string }[];
  const project = list.find((row) => row.identifier === "ORC")!;
  const issues = projects + project.id + "/issues/";
  const headers = await token(page);
  const serial = randomUUID().slice(0, 7);
  const name = (ar ? "دفعة المراجعة " : "Review batch ") + serial;
  const saved = await page.request.post("/api/pz/templates/", {
    headers,
    data: { kind: "work_item", name: { en: name, ar: name } },
  });
  expect(saved.status(), await saved.text()).toBe(201);
  const draft = await saved.json();
  const path = "/api/pz/templates/" + draft.id + "/";
  let runPath = "";
  let kept = "";
  try {
    const prepared = await page.request.patch(path, {
      headers,
      data: {
        draft_rev: draft.draft_rev,
        draft: {
          ...draft.draft,
          variables: [
            { key: "task", type: "text", name: { en: "Task", ar: "المهمة" }, required: true },
            { key: "day", type: "date", name: { en: "Day", ar: "اليوم" }, required: true },
            { key: "buddy", type: "person", name: { en: "Buddy", ar: "المرافق" }, required: true },
            {
              key: "place",
              type: "choice",
              name: { en: "Location", ar: "الموقع" },
              options: [
                { key: "office", name: { en: "Office", ar: "المكتب" } },
                { key: "remote", name: { en: "Remote", ar: "عن بُعد" } },
              ],
              required: true,
            },
          ],
          items: [{ n: 1, title: "{{task}}", due: "{{day}}", assignees: [{ var: "buddy" }] }],
        },
      },
    });
    expect(prepared.status(), await prepared.text()).toBe(200);
    const published = await page.request.post(path + "publish/", { headers });
    expect(published.status(), await published.text()).toBe(201);
    const url = space + "/templates/" + draft.id + "/many";
    await page.goto(space + "/projects/" + project.id + "/issues/");
    await expect(page.locator('a[href*="/browse/ORC-"]').first()).toBeVisible();
    await newWorkItem(page).click();
    await page.getByRole("combobox", { name: copy("templates.from.choose"), exact: true }).click();
    await page.getByPlaceholder(copy("templates.search")).last().fill(serial);
    await page.getByRole("option").filter({ hasText: name }).click();
    await page.locator("#pz-field-task").fill(name);
    if (size(page) === "phone") {
      await expect(button(page, "templates.many.action")).toHaveCount(0);
      await page.goto(url);
      await expect(page.getByText(copy("templates.many.wider"))).toBeVisible();
      await expect(page.getByRole("grid")).toHaveCount(0);
      return;
    }
    await button(page, "templates.many.action").click();
    await expect(page).toHaveURL((address) => address.pathname.replace(/\/$/, "") === url);
    const grid = page.getByRole("grid", { name: copy("templates.many.action") });
    const cell = (row: number, column: number) => grid.locator(`[data-cell="${row}-${column}"]`);
    await expect(cell(0, 0)).toHaveValue(name);
    await cell(0, 0).focus();
    await page.keyboard.press(ar ? "ArrowLeft" : "ArrowRight");
    await expect(cell(0, 1)).toBeFocused();
    await page.keyboard.type("bad");
    await page.keyboard.press("Escape");
    await expect(cell(0, 1)).toHaveValue("");
    const who = "manager-" + language() + "@e2e.example.com";
    const day = ar ? "١٩ يناير ٢٠٢٧" : "19 Jan 2027";
    const location = ar ? "المكتب" : "Office";
    const lines = Array.from({ length: 12 }, (_, index) =>
      [name + " " + (index + 1), day, index === 2 ? "sam" : who, index === 2 ? "Hybrid" : location].join("\t")
    ).join("\r\n");
    await cell(0, 0).focus();
    await cell(0, 0).evaluate((input, text) => {
      const data = new DataTransfer();
      data.setData("text/plain", text);
      input.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
    }, lines);
    await expect(cell(11, 0)).toHaveValue(name + " 12");
    await expect(cell(2, 2)).toHaveAttribute("aria-invalid", "true");
    await expect(cell(2, 2)).toHaveAccessibleDescription(copy("templates.many.person"));
    await expect(cell(2, 3)).toHaveAttribute("aria-invalid", "true");
    const create = page.getByRole("button", {
      name: copy("templates.many.create").replace("{rows}", "12"),
      exact: true,
    });
    await expect(create).toBeDisabled();
    await screen(page, "template-sheet-errors");
    await cell(2, 2).fill(who);
    await cell(1, 3).focus();
    await page.keyboard.press("Control+d");
    await expect(cell(2, 3)).toHaveValue(location);
    await expect(create).toBeEnabled();
    await page.getByRole("button", { name: copy("templates.many.preview").replace("{n}", "2") }).click();
    const pane = page.locator("aside").filter({ hasText: name + " 2" });
    await expect(pane).toBeVisible();
    await page.screenshot({ path: info.outputPath("template-sheet.png"), animations: "disabled" });
    const pending = page.waitForResponse((response) => response.url().endsWith(path + "runs/"));
    await create.press("Enter");
    const response = await pending;
    expect(response.status(), await response.text()).toBe(202);
    expect(response.request().postDataJSON()).toMatchObject({
      version: 1,
      cells: "text",
      target: { project: project.id },
    });
    const run = await response.json();
    runPath = "/api/pz/template-runs/" + run.id + "/";
    await expect(page).toHaveURL(new RegExp("/templates/runs/" + run.id));
    const undo = button(page, "templates.run.take_back");
    await expect(undo).toBeVisible({ timeout: 80_000 });
    const completed = await (await page.request.get(runPath)).json();
    expect(completed.done).toBe(12);
    expect(completed.item_count).toBe(12);
    kept = completed.instances[0].root.id;
    const member = await visit("member");
    const posted = await member.request.post(issues + kept + "/comments/", {
      headers: await token(member),
      data: { comment_html: "<p>Reviewed.</p>" },
    });
    expect(posted.status(), await posted.text()).toBe(201);
    await page.reload();
    await undo.click();
    const dialog = page.getByRole("dialog", { name: copy("templates.run.ask") });
    await expect(dialog.getByRole("button").first()).toBeFocused();
    await screen(page, "template-take-back");
    const result = page.waitForResponse((reply) => reply.url().endsWith(runPath + "undo/"));
    await button(dialog, "templates.run.take_back").click();
    const after = await (await result).json();
    expect(after.instances.filter((item: { state: string }) => item.state === "undone")).toHaveLength(11);
    expect(after.instances[0].state).toBe("kept");
    await expect(page.getByText(copy("templates.run.state.kept"), { exact: true })).toBeVisible();
    await expect(undo).toHaveCount(0);
    await page.goto(space + "/browse/" + completed.instances[0].root.ref + "/");
    await expect(page.getByRole("link", { name, exact: true })).toBeVisible();
    await member.goto(space + "/browse/" + completed.instances[0].root.ref + "/");
    await expect(member.getByRole("link", { name, exact: true })).toHaveCount(0);
  } finally {
    if (runPath) await page.request.post(runPath + "undo/", { headers });
    if (kept) await page.request.delete(issues + kept + "/", { headers });
    await page.request.delete(path, { headers });
  }
});
