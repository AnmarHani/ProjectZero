// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

type TItem = { id: string; sequence_id: number };
async function person(page: Page) {
  return (await (await page.request.get("/api/users/me/")).json()).id as string;
}

test("a work item becomes a private template with sub-items and two person variables", async ({ visit }, info) => {
  test.setTimeout(200_000);
  const editor = await visit("manager");
  const helper = await visit("member");
  const viewer = await visit("viewer");
  const ar = language() === "ar";
  const projects = `/api/workspaces${space}/projects/`;
  const list = (await (await editor.request.get(projects)).json()) as { id: string; identifier: string }[];
  const project = list.find((row) => row.identifier === "ORC")!;
  const base = projects + project.id + "/issues/";
  const { csrf_token } = await (await editor.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(editor.url()).origin };
  const title = (ar ? "تجهيز فرع جديد " : "Open a new office ") + randomUUID().slice(0, 7);
  const create = async (data: object) => {
    const response = await editor.request.post(base, { headers, data });
    expect(response.status(), await response.text()).toBe(201);
    return (await response.json()) as TItem;
  };
  const task = await create({ name: title, assignee_ids: [await person(editor), await person(helper)] });
  let child: TItem | undefined;
  let saved: string | undefined;
  try {
    child = await create({ name: ar ? "طلب الأثاث" : "Order furniture", parent_id: task.id });
    const comment = await editor.request.post(base + task.id + "/comments/", {
      headers,
      data: { comment_html: "<p>One-time instruction</p>" },
    });
    expect(comment.ok(), await comment.text()).toBe(true);
    const url = `${space}/browse/ORC-${task.sequence_id}/`;
    const options = (page: Page) =>
      page.getByRole("button", { name: ar ? "الخيارات" : "Options", exact: true }).first();
    const menu = (page: Page) => page.getByRole("menuitem", { name: copy("templates.save.menu"), exact: true });
    await viewer.goto(url);
    await options(viewer).click();
    await expect(viewer.getByRole("menu")).toBeVisible();
    await expect(menu(viewer)).toHaveCount(0);
    await editor.goto(url);
    const trigger = options(editor);
    const dialog = editor.getByRole("dialog", { name: new RegExp(title) });
    const name = dialog.getByRole("textbox", { name: copy("common.name." + language()) });
    const open = async () => {
      await trigger.click();
      await menu(editor).click();
      await expect(dialog).toBeVisible();
      await expect(name).toHaveValue(title);
      await expect(name).toBeFocused();
    };
    await open();
    await editor.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    await expect(trigger).toBeFocused();
    await editor.emulateMedia({ colorScheme: "dark" });
    await open();
    const copied = dialog.getByRole("list", { name: copy("templates.save.copied_heading"), exact: true });
    const omitted = dialog.getByRole("list", { name: copy("templates.save.not_copied_heading"), exact: true });
    await expect(copied).toContainText(ar ? "عنصرا عمل" : "2 work items");
    await expect(omitted).toContainText(ar ? "التعليقات" : "Comments");
    const tick = dialog.getByRole("checkbox");
    await expect(tick).toBeChecked();
    await tick.click();
    await expect(omitted).toContainText(ar ? "تكليفان" : "2 assignments");
    await screen(editor, "save-template");
    await editor.screenshot({ path: info.outputPath("save-template.png"), animations: "disabled" });
    await tick.click();
    await expect(omitted).not.toContainText(ar ? "تكليفان" : "2 assignments");
    await expect(tick).toBeChecked();
    const reply = editor.waitForResponse(
      (response) => response.url().endsWith("/api/pz/templates/from/") && response.request().method() === "POST"
    );
    await button(dialog, "templates.save.submit").click();
    const posted = await reply;
    expect(posted.status(), await posted.text()).toBe(201);
    saved = (await posted.json()).id as string;
    await button(editor, "templates.save.open").click();
    await expect(editor).toHaveURL(new RegExp("/templates/" + saved));
    await editor.getByRole("tab", { name: copy("templates.editor.variables") }).click();
    const variable = (number: number) =>
      editor.getByRole("button", {
        name: `${ar ? "الشخص" : "Person"} ${number} ${copy("templates.editor.type.person")}`,
        exact: true,
      });
    await expect(variable(1)).toBeVisible();
    await expect(variable(2)).toBeVisible();
    const response = await editor.request.get("/api/pz/templates/" + saved + "/");
    const detail = await response.json();
    expect(detail.payload.items).toHaveLength(2);
    expect(detail.payload.variables).toHaveLength(2);
    expect(JSON.stringify(detail.payload)).not.toContain("One-time instruction");
  } finally {
    if (saved) await editor.request.delete("/api/pz/templates/" + saved + "/", { headers });
    if (child) await editor.request.delete(base + child.id + "/", { headers });
    await editor.request.delete(base + task.id + "/", { headers });
  }
});
