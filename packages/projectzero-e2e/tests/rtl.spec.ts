// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { button, expect, language, screen, size, space, switchLayout, test } from "./helpers.js";

test("mirrors directional navigation and keeps the sign-in address left to right", async ({ visit }, info) => {
  const guest = await visit();
  await guest.goto("/");
  const email = guest.locator('input[type="email"]');
  await expect(email).toHaveCSS("direction", "ltr");
  await expect(email).toHaveCSS("text-align", /^(left|start)$/);
  await screen(guest, "sign-in-address-direction");
  await guest.screenshot({ path: info.outputPath("sign-in-address-direction.png"), animations: "disabled" });

  const manager = await visit("manager");
  const api = await manager.request.get(`/api/workspaces${space}/projects/`);
  expect(api.ok()).toBe(true);
  const project = ((await api.json()) as { identifier: string; id: string }[]).find(
    ({ identifier }) => identifier === "ORC"
  );
  if (!project) throw new Error("Cedar needs the Orchard project");
  await manager.goto(`${space}/settings/projects/${project.id}/features/cycles/`);
  await expect(manager).toHaveTitle(language() === "ar" ? /الدورات/ : /Cycles/);
  const phone = size(manager) === "phone";
  const iconScale = language() === "ar" ? "-1 1" : "none";
  const settingsMenu = button(manager, "screens.settings.menu");
  if (phone) {
    const path = manager.locator("[data-settings-active-page]");
    await expect(path).toContainText(language() === "ar" ? "الدورات" : "Cycles");
    await expect(manager.locator(".pz-mirror-inline:has(+ [data-settings-active-page])")).toHaveCSS("scale", iconScale);
    await settingsMenu.click();
  }
  const arrow = button(manager, "screens.settings.back_to_project").locator(".pz-mirror-inline");
  await expect(arrow).toBeVisible();
  await expect(arrow).toHaveCSS("scale", iconScale);
  if (phone) {
    await screen(manager, "project-settings-menu");
    await manager.screenshot({ path: info.outputPath("project-settings-menu.png"), animations: "disabled" });
    await settingsMenu.click();
    await expect(arrow).toBeHidden();
  }
  await screen(manager, "project-feature-navigation");
  await manager.screenshot({ path: info.outputPath("project-feature-navigation.png"), animations: "disabled" });
});

test("keeps a work item preview at the reading end and profile content usable on a phone", async ({ visit }, info) => {
  const manager = await visit("manager");
  const api = await manager.request.get(`/api/workspaces${space}/projects/`);
  expect(api.ok()).toBe(true);
  const project = ((await api.json()) as { identifier: string; id: string }[]).find(
    ({ identifier }) => identifier === "ORC"
  );
  if (!project) throw new Error("Cedar needs the Orchard project");
  await manager.goto(`${space}/projects/${project.id}/issues/`);
  await switchLayout(manager, "list");
  // The row also contains property buttons. Click its title so the tap opens the preview.
  const issueTitle = "Seed inventory 1";
  await manager.getByText(issueTitle, { exact: true }).click();
  const view = manager.locator('#full-screen-portal [data-peek-mode="side-peek"]');
  await expect(view).toBeVisible();
  await expect(view).toHaveCSS("inset-inline-end", "0px");
  const bounds = await view.boundingBox();
  const portal = await manager.locator("#full-screen-portal").boundingBox();
  if (!bounds || !portal) throw new Error("The side peek and its portal must be visible");
  if (language() === "ar") expect(Math.abs(bounds.x - portal.x)).toBeLessThan(2);
  else expect(Math.abs(bounds.x + bounds.width - portal.x - portal.width)).toBeLessThan(2);
  await screen(manager, "work-item-peek-direction");
  await manager.screenshot({ path: info.outputPath("work-item-peek-direction.png"), animations: "disabled" });

  await manager.goto("/settings/profile/general/");
  const profile = manager.locator('input[name="display_name"]');
  await expect(profile).toBeVisible();
  if (size(manager) === "phone") {
    const profileSelect = manager.getByRole("combobox", { name: /Profile settings|إعدادات الملف الشخصي/i });
    await expect(profileSelect).toBeVisible();
    const field = await profile.boundingBox();
    if (!field) throw new Error("The phone profile settings form must have room");
    expect(field.width).toBeGreaterThan(180);
  }
  await screen(manager, "profile-settings-direction");
  await manager.screenshot({ path: info.outputPath("profile-settings-direction.png"), animations: "disabled" });
});
