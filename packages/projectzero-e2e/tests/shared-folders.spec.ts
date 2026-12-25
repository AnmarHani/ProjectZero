// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, pickAudience, screen, test } from "./helpers.js";

test("a shared folder can hold projects and lists outside a department", async ({ visit }, info) => {
  test.setTimeout(150_000);
  const page = await visit("admin");
  const sidebar = page.locator("#main-sidebar");
  if ((await sidebar.getAttribute("aria-hidden")) === "true") {
    await page.locator('#main-sidebar ~ main button[aria-controls="main-sidebar"]').first().press("Enter");
  }
  await sidebar.locator('[data-add-place="organization"]').click();
  const menu = page.getByRole("menu");
  await Promise.all(
    ["shared", "shared_list", "shared_folder"].map((key) =>
      expect(menu.getByText(copy("places.add." + key + ".label"), { exact: true })).toBeVisible()
    )
  );
  await expect(menu.getByText(copy("places.add.type.label"), { exact: true })).toHaveCount(0);
  await page.screenshot({ path: info.outputPath("shared-places.png") });
  await menu.getByText(copy("places.add.shared_folder.label"), { exact: true }).click();
  const dialog = page.getByRole("dialog");
  const name = "Portfolio " + randomUUID().slice(0, 6);
  await dialog.locator('input[dir="ltr"]').fill(name);
  const [created] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === "/api/pz/folders/" && r.request().method() === "POST"),
    button(dialog, "places.folder.create").press("Enter"),
  ]);
  expect(created.status(), await created.text()).toBe(201);
  const { id } = (await created.json()) as { id: string };
  try {
    await expect(dialog).toBeHidden();
    const folder = sidebar.getByText(name, { exact: true }).first();
    await expect(folder).toBeVisible();
    await folder.click();
    const add = sidebar.locator('[data-add-place="' + id + '"]');
    await add.click();
    await expect(menu.getByText(copy("places.add.project.label"), { exact: true })).toBeVisible();
    await expect(menu.getByText(copy("places.add.list.label"), { exact: true })).toBeVisible();
    await expect(menu.getByText(copy("places.add.type.label"), { exact: true })).toHaveCount(0);
    await screen(page, "shared-folder");
    await page.screenshot({ path: info.outputPath("shared-folder.png") });
    await page.keyboard.press("Escape");
    const member = await visit("member");
    const tree = await member.request.get("/api/pz/tree/");
    expect(tree.ok()).toBe(true);
    expect(await tree.text()).not.toContain(id);
    await folder.hover();
    await sidebar.getByRole("button", { name: copy("places.more").replace("{name}", name) }).click();
    await menu.getByText(copy("people-and-roles.menu"), { exact: true }).click();
    const person = "Member " + language().toUpperCase();
    await pickAudience(page, person);
    const [grant] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === "/api/pz/grants/" && r.request().method() === "POST"),
      button(page, "people-and-roles.add.button").click(),
    ]);
    expect(grant.status(), await grant.text()).toBe(201);
    await expect(page.getByRole("listitem").filter({ hasText: person }).first()).toBeVisible();
    await screen(page, "shared-folder-access");
    const after = await member.request.get("/api/pz/tree/");
    expect(await after.text()).toContain(id);
  } finally {
    const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
    const response = await page.request.delete("/api/pz/folders/" + id + "/", {
      headers: { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin },
    });
    expect(response.status()).toBe(204);
  }
});
