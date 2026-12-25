// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, choose, copy, expect, headersFor, language, screen, space, test } from "./helpers.js";

const sets = "/api/pz/status-sets/";
const place = { organization: true };
type Status = { id: string; group: string; label: string };
type Set = { id: string; label: string; statuses: Status[] };

test("status settings create and reorder a bilingual status and protect Todo", async ({ visit }, info) => {
  test.skip(!["chromium-desktop", "chromium-phone-ar"].includes(info.project.name));
  const page = await visit("admin");
  const headers = await headersFor(page);
  const suffix = randomUUID().slice(0, 7);
  const setName = "Service review " + suffix;
  const status = "Supplier review " + suffix;
  const arabic = "مراجعة المورّد " + suffix;
  const shown = language() === "ar" ? arabic : status;
  let setId: string | undefined;
  try {
    await page.emulateMedia({ colorScheme: language() === "ar" ? "dark" : "light" });
    await page.goto(space + "/settings/statuses/");
    await button(page, "statuses.new_set").click();
    const creation = page.getByRole("dialog", { name: copy("statuses.new_set"), exact: true });
    await creation.getByRole("textbox", { name: copy("common.name.en") }).fill(setName);
    const [made] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === sets && r.request().method() === "POST"),
      creation.locator('button[type="submit"]').click(),
    ]);
    expect(made.status(), await made.text()).toBe(201);
    setId = ((await made.json()) as Set).id;
    await expect(creation).toBeHidden();
    await expect(page.getByText(copy("statuses.unused_set"))).toBeVisible();

    const blocked = copy("statuses.groups.blocked");
    const group = page.getByRole("region", { name: blocked, exact: true });
    await group
      .getByRole("button", { name: copy("statuses.add_in_group").replace("{group}", blocked), exact: true })
      .click();
    const editor = page.getByRole("dialog", { name: copy("statuses.add_status"), exact: true });
    await editor.getByRole("textbox", { name: copy("common.name.en") }).fill(status);
    await editor.getByRole("textbox", { name: copy("common.name.ar") }).fill(arabic);
    await editor.locator('button[type="submit"]').click();
    await expect(editor).toBeHidden();
    const row = group.getByRole("listitem").filter({ hasText: shown });
    await expect(row.getByText(status, { exact: true })).toBeVisible();
    await expect(row.getByText(arabic, { exact: true })).toBeVisible();

    await row.getByRole("button").press("Enter");
    await page.getByRole("menuitem", { name: copy("statuses.move_up"), exact: true }).press("Enter");
    await expect(group.getByRole("listitem").first()).toContainText(shown);
    if (!info.project.use.hasTouch) {
      const last = group.getByRole("listitem").last();
      const box = await last.boundingBox();
      if (!box) throw new Error("The Blocked row must be visible before dragging");
      await row.locator('[draggable="true"]').dragTo(last, { targetPosition: { x: 8, y: box.height - 3 } });
      await expect(last).toContainText(shown);
    }
    const required = page
      .getByRole("region", { name: copy("statuses.groups.unstarted"), exact: true })
      .getByRole("listitem");
    await required.getByRole("button").click();
    await page.getByRole("menuitem", { name: copy("statuses.delete_status"), exact: true }).click();
    const remove = page.getByRole("dialog", { name: copy("statuses.delete_status"), exact: true });
    await expect(remove.getByText(copy("statuses.keep_required"), { exact: true })).toBeVisible();
    await expect(remove.locator('button[type="submit"]')).toBeDisabled();
    await page.keyboard.press("Escape");
    await expect(remove).toBeHidden();
    await screen(page, "status-set-editor");
    await page.screenshot({ path: info.outputPath("status-set-editor.png"), animations: "disabled" });
  } finally {
    if (setId) await page.request.delete(sets + setId + "/", { headers });
  }
});

test("project statuses show their shared set and require review of a changed mapping", async ({ visit }, info) => {
  test.skip(!["chromium-desktop", "chromium-phone-ar"].includes(info.project.name));
  const page = await visit("admin");
  const headers = await headersFor(page);
  const suffix = randomUUID().slice(0, 7);
  const targetName = "Field work " + suffix;
  const projects = `/api/workspaces${space}/projects/`;
  let project: string | undefined;
  let target: Set | undefined;
  let original: string | undefined;
  try {
    const createdSet = await page.request.post(sets, { headers, data: { place, name: { en: targetName } } });
    expect(createdSet.status(), await createdSet.text()).toBe(201);
    target = (await createdSet.json()) as Set;
    const blocked = target.statuses.find(({ group }) => group === "blocked")!;
    const todo = target.statuses.find(({ group }) => group === "unstarted")!;
    const removed = await page.request.delete(`${sets}${target.id}/statuses/${blocked.id}/`, { headers });
    expect(removed.status(), await removed.text()).toBe(204);
    const created = await page.request.post(projects, {
      headers,
      data: { name: "Field requests " + suffix, identifier: "ST" + suffix.toUpperCase() },
    });
    expect(created.status(), await created.text()).toBe(201);
    project = ((await created.json()) as { id: string }).id;
    const projectSet = `/api/pz/projects/${project}/status-set/`;
    original = ((await (await page.request.get(projectSet)).json()) as { set: Set }).set.id;

    await page.goto(`${space}/settings/projects/${project}/states/`);
    await expect(page.getByRole("link", { name: copy("statuses.open_set"), exact: true })).toBeVisible();
    const group = copy("statuses.groups.blocked");
    await expect(
      page.getByRole("button", { name: copy("statuses.add_in_group").replace("{group}", group), exact: true })
    ).toHaveCount(0);
    await button(page, "statuses.use_another").click();
    const dialog = page.getByRole("dialog", { name: copy("statuses.use_another"), exact: true });
    await choose(page, dialog.getByRole("combobox", { name: copy("statuses.select_set"), exact: true }), targetName);
    await button(dialog, "statuses.review_mapping").click();
    const mapping = dialog.getByRole("combobox", {
      name: copy("statuses.map_status").replace("{status}", group),
      exact: true,
    });
    await expect(mapping).toBeVisible();
    const save = button(dialog, "statuses.use_set");
    await expect(save).toBeDisabled();
    await choose(page, mapping, todo.label);

    const edited = await page.request.patch(`${sets}${target.id}/statuses/${todo.id}/`, {
      headers,
      data: { color: "#335588" },
    });
    expect(edited.status(), await edited.text()).toBe(200);
    await save.click();
    await expect(dialog.getByRole("status").filter({ hasText: copy("statuses.review_again") })).toBeVisible();
    await expect(save).toBeDisabled();
    await choose(page, mapping, todo.label);
    await page.screenshot({ path: info.outputPath("status-set-mapping.png"), animations: "disabled" });
    await save.click();
    await expect(dialog).toBeHidden();
    await expect(page.getByText(targetName, { exact: false })).toBeVisible();
  } finally {
    if (project) {
      if (original && target) {
        const url = `/api/pz/projects/${project}/status-set/`;
        const current = (await (await page.request.get(url)).json()) as { set: Set };
        if (current.set.id === target.id) {
          const preview = (await (await page.request.get(url + "preview/", { params: { set: original } })).json()) as {
            token: string;
            map: { from: Status; to: Status }[];
          };
          await page.request.put(url, {
            headers,
            data: {
              set: original,
              token: preview.token,
              map: Object.fromEntries(preview.map.map((row) => [row.from.id, row.to.id])),
            },
          });
        }
      }
      await page.request.delete(projects + project + "/", { headers });
    }
    if (target) await page.request.delete(sets + target.id + "/", { headers });
  }
});
