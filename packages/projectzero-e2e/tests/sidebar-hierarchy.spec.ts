// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { copy, expect, screen, test } from "./helpers.js";

test("the tree starts with the visible departments without a repeated organization header", async ({ visit }) => {
  const page = await visit("department");
  const sidebar = page.locator("#main-sidebar");
  const response = await page.request.get("/api/pz/tree/");
  expect(response.ok()).toBe(true);
  const tree = (await response.json()) as { departments: { label: string; code: string }[]; projects: unknown[] };
  const department = tree.departments.find((d) => d.code === "OPS")!;
  if ((await sidebar.getAttribute("aria-hidden")) === "true") {
    await page.locator('#main-sidebar ~ main button[aria-controls="main-sidebar"]').first().press("Enter");
  }
  const header = sidebar
    .getByText(copy(tree.projects.length ? "places.tree" : "places.departments"), { exact: true })
    .first();
  await expect(header).toBeVisible();
  const entry = sidebar.getByRole("link", { name: department.label, exact: true });
  await expect(entry).toBeVisible();
  await header.click();
  await expect(entry).toBeHidden();
  await header.click();
  await expect(entry).toBeVisible();
  const toggle = sidebar.getByRole("button", {
    name: copy("shell.navigation.contents_of").replace("{name}", department.label),
    exact: true,
  });
  if ((await toggle.getAttribute("aria-expanded")) === "false") await toggle.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await screen(page, "department-tree");
});
