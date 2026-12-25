// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

const root = `/api/workspaces${space}/`;

async function writeHeaders(page: Page) {
  const token = await page.request.get("/auth/get-csrf-token/");
  expect(token.ok()).toBe(true);
  const { csrf_token } = (await token.json()) as { csrf_token: string };
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
}

async function viewDetails(page: Page, action: string) {
  const header = page
    .getByRole("img", { name: copy("views.everyone"), exact: true })
    .locator("xpath=ancestor::*[.//button[@aria-label='More actions']][1]");
  await header.getByRole("button", { name: "More actions", exact: true }).press("Enter");
  await page.getByRole("menuitem", { name: action, exact: true }).press("Enter");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  return dialog;
}

test("a reader finds a project View in the directory and saves a private copy with its own controls", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const owner = await visit("manager");
  const reader = await visit("member");
  const projects = (await (await owner.request.get(root + "projects/")).json()) as { id: string; identifier: string }[];
  const project = projects.find((item) => item.identifier === "ORC");
  expect(project).toBeDefined();
  const collection = `${root}projects/${project!.id}/views/`;
  const headers = await writeHeaders(owner);
  const memberHeaders = await writeHeaders(reader);
  const suffix = randomUUID().slice(0, 8);
  const title = (arabic ? "خطة التسليم " : "Delivery plan ") + suffix;
  const privateTitle = (arabic ? "نسختي " : "My plan ") + suffix;
  const display = { layout: "list", pz_controls: ["ordering"] };
  const created = await owner.request.post(collection, {
    headers,
    data: { name: title, display_filters: display, pz: { sharing: "everyone", audience: [] } },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: string };
  const detail = `${collection}${id}/`;
  const viewUrl = `${space}/projects/${project!.id}/views/${id}`;
  let privateDetail: string | undefined;
  try {
    if (!arabic) {
      await owner.goto(viewUrl);
      const dialog = await viewDetails(owner, "Edit");
      await dialog.getByText(copy("views.controls.title"), { exact: true }).click();
      await expect(dialog.getByRole("checkbox", { name: copy("views.controls.layout") })).not.toBeChecked();
      await expect(dialog.getByRole("checkbox", { name: copy("views.controls.ordering") })).toBeChecked();
      await owner.keyboard.press("Escape");
    }
    await reader.goto(space + "/workspace-views/");
    const search = reader.getByLabel(copy("views.search"), { exact: true });
    const link = reader.getByRole("link").filter({ hasText: title });
    const tab = (name: string) =>
      reader.getByRole("tab", {
        name: copy((name === "mine" || name === "shared" ? "views.directory." : "docs.tabs.") + name),
        exact: true,
      });
    await expect(tab("all")).toHaveAttribute("aria-selected", "true");
    await expect(link).toBeVisible();
    await search.fill("missing-" + suffix);
    await expect(link).toHaveCount(0);
    await search.fill(suffix);
    await expect(link).toBeVisible();
    const selectTab = async (name: string) => {
      await tab(name).press("Enter");
      await expect(tab(name)).toHaveAttribute("aria-selected", "true");
    };
    await selectTab("mine");
    await expect(link).toHaveCount(0);
    await selectTab("favorites");
    await expect(link).toHaveCount(0);
    await selectTab("shared");
    await expect(link).toBeVisible();
    await screen(reader, "shared-view-directory");
    await link.press("Enter");
    await expect(reader).toHaveURL(new RegExp(`${viewUrl}/?$`));
    await expect(button(reader, "views.private_copy")).toBeVisible();
    const layout = { name: arabic ? "التخطيط" : "Layout", exact: true };
    await expect(reader.getByRole("tablist", layout)).toHaveCount(0);
    await expect(reader.getByRole("button", layout)).toHaveCount(0);
    const refused = await reader.request.patch(detail, {
      headers: memberHeaders,
      data: { display_filters: { ...display, pz_controls: ["layout"] } },
    });
    expect(refused.status()).toBe(403);
    if (!arabic) {
      const details = await viewDetails(reader, copy("views.details"));
      await expect(details.getByText(copy("views.controls.title"), { exact: true })).toHaveCount(0);
      await reader.keyboard.press("Escape");
      await expect(details).toBeHidden();
    }

    await button(reader, "views.private_copy").press("Enter");
    const dialog = reader.getByRole("dialog");
    await dialog.locator('input[name="name"]').fill(privateTitle);
    const [saved] = await Promise.all([
      reader.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === collection),
      dialog.locator('button[type="submit"]').press("Enter"),
    ]);
    expect(saved.status()).toBe(201);
    const duplicate = await saved.json();
    privateDetail = `${collection}${duplicate.id}/`;
    expect(duplicate).toMatchObject({
      name: privateTitle,
      access: 0,
      display_filters: { layout: "list", pz_controls: [] },
      pz: { is_mine: true, sharing: "private", audience: [] },
    });
    expect((await owner.request.get(privateDetail)).status()).toBe(404);
    expect(await (await owner.request.get(detail)).json()).toMatchObject({ name: title, display_filters: display });
    await reader.goto(space + "/workspace-views/");
    await selectTab("mine");
    await search.fill(suffix);
    await expect(reader.getByRole("link").filter({ hasText: privateTitle })).toBeVisible();
    await expect(link).toHaveCount(0);
  } finally {
    try {
      if (privateDetail)
        expect((await reader.request.delete(privateDetail, { headers: memberHeaders })).status()).toBe(204);
    } finally {
      expect((await owner.request.delete(detail, { headers })).status()).toBe(204);
    }
  }
});
