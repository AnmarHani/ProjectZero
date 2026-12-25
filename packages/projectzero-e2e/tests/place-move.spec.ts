// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, choose, copy, expect, screen, space, test } from "./helpers.js";

test("a move shows changed access before confirmation and refreshes a stale preview", async ({ visit }, info) => {
  test.setTimeout(180_000);
  const page = await visit("admin");
  const reader = await visit("member");
  const { id: person, display_name: name } = (await (await reader.request.get("/api/users/me/")).json()) as {
    id: string;
    display_name: string;
  };
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const projects = `/api/workspaces${space}/projects/`;
  const suffix = randomUUID().slice(0, 6);
  const folderName = "Portfolio " + suffix;
  const create = await page.request.post("/api/pz/folders/", { headers, data: { name: { en: folderName } } });
  expect(create.status(), await create.text()).toBe(201);
  const { id: folder } = (await create.json()) as { id: string };
  let project: string | undefined;
  try {
    const created = await page.request.post(projects, {
      headers,
      data: { name: "Launch " + suffix, identifier: "MV" + suffix.toUpperCase() },
    });
    expect(created.status(), await created.text()).toBe(201);
    project = ((await created.json()) as { id: string }).id;
    const view = page.getByRole("dialog").filter({ has: page.locator("[data-move-preview]") });
    const submit = button(view, "places.move.confirm.project");
    const open = async (theme: "light" | "dark") => {
      await page.emulateMedia({ colorScheme: theme });
      await page.reload();
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      const sidebar = page.locator("#main-sidebar");
      if ((await sidebar.getAttribute("aria-hidden")) === "true") {
        await page.locator('#main-sidebar ~ main button[aria-controls="main-sidebar"]').first().press("Enter");
      }
      const row = sidebar.locator(`[id="${project}"]`);
      const trigger = row.locator('button[aria-haspopup="menu"]');
      if (info.project.use.hasTouch) await trigger.tap();
      else {
        await row.hover();
        await trigger.click();
      }
      await page.getByRole("menu").getByText(copy("places.move_to"), { exact: true }).click();
      await expect(submit).toBeDisabled();
      await choose(page, view.getByRole("combobox", { name: copy("places.move_to"), exact: true }), folderName);
      await expect(submit).toBeEnabled();
    };
    const submitMove = async (expected: number) => {
      const [response] = await Promise.all([
        page.waitForResponse((r) => new URL(r.url()).pathname === "/api/pz/places/" && r.request().method() === "PUT"),
        submit.press("Enter"),
      ]);
      expect(response.status(), await response.text()).toBe(expected);
    };
    const capture = async (theme: string) => {
      await expect(view.locator('[data-move-group="gain"]')).toContainText(name);
      await screen(page, "move-preview-" + theme);
      await page.screenshot({ path: info.outputPath(`move-${theme}.png`), animations: "disabled" });
    };
    await open("light");
    await expect(view.getByText(copy("places.move.unchanged"))).toBeVisible();
    const options = await page.request.get("/api/pz/grants/", { params: { place: JSON.stringify({ folder }) } });
    const { roles } = (await options.json()) as { roles: { key: string; id: string }[] };
    const role = roles.find((r) => r.key === "reader")!.id;
    const grant = await page.request.post("/api/pz/grants/", {
      headers,
      data: { place: { folder }, role, audience: [{ kind: "person", id: person }] },
    });
    expect(grant.status(), await grant.text()).toBe(201);
    await submitMove(409);
    await expect(view.getByRole("alert")).toHaveText(copy("places.move.changed"));
    await capture("light");
    expect(await (await reader.request.get("/api/pz/tree/")).text()).not.toContain(project);
    await open("dark");
    await capture("dark");
    await submitMove(204);
    await expect(view).toBeHidden();
    const sidebar = page.locator("#main-sidebar");
    await sidebar.getByText(folderName, { exact: true }).click();
    await expect(sidebar.locator(`[id="${project}"]`)).toBeVisible();
    expect(await (await reader.request.get("/api/pz/tree/")).text()).toContain(project);
  } finally {
    if (project) {
      const deleted = await page.request.delete(projects + project + "/", { headers });
      expect(deleted.status(), await deleted.text()).toBe(204);
    }
    expect((await page.request.delete("/api/pz/folders/" + folder + "/", { headers })).status()).toBe(204);
  }
});
