// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { choose, copy, expect, language, screen, space, test } from "./helpers.js";

const calendar = "/api/pz/meetings/calendar/";
const projects = `/api/workspaces${space}/projects/`;

async function get<T>(page: Page, path: string) {
  const response = await page.request.get(path);
  expect(response.ok(), path).toBe(true);
  return (await response.json()) as T;
}

test("the host saves meeting notes and explicitly creates a task the shared calendar reader cannot open", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(150_000);
  const host = await visit("manager");
  const viewer = await visit("member");
  const { id: viewerId } = await get<{ id: string }>(viewer, "/api/users/me/");
  const { csrf_token } = await get<{ csrf_token: string }>(host, "/auth/get-csrf-token/");
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(host.url()).origin };
  const destination = (await get<{ id: string; identifier: string; name: string }[]>(host, projects)).find(
    ({ identifier }) => identifier === "NUR"
  );
  if (!destination) throw new Error("Cedar needs the private Nursery project");

  const id = randomUUID();
  const suffix = id.slice(0, 8);
  const title = (arabic ? "مراجعة المخزون " : "Inventory review ") + suffix;
  const description = (arabic ? "تفاصيل المراجعة " : "Review details ") + suffix;
  const agenda = (arabic ? "الطلبات الحالية " : "Current orders ") + suffix;
  const outcomes = (arabic ? "مراجعة الكميات " : "Verify quantities ") + suffix;
  const action = (arabic ? "طلب المستلزمات " : "Order supplies ") + suffix;
  const date = await host.evaluate(() => new Date().toLocaleDateString("sv-SE").slice(0, 7));
  const startsAt = date + "-12T10:00:00Z";
  const endsAt = date + "-12T11:00:00Z";
  const meeting = calendar + id + "/";
  const notes = `/api/pz/meetings/${id}/notes/`;
  const share = `/api/pz/meetings/shares/${viewerId}/`;
  const itemBase = `${projects}${destination.id}/issues/`;
  let itemId: string | undefined;
  let ownsShare = false;
  let made = false;
  try {
    const created = await host.request.post(calendar, {
      headers,
      data: { id, title, starts_at: startsAt, ends_at: endsAt, place: "Cedar", attendee_ids: [] },
    });
    expect(created.status(), await created.text()).toBe(201);
    made = true;
    const { shared_with } = await get<{ shared_with: { id: string }[] }>(
      host,
      `${calendar}?start=${date}-01T00:00:00Z&end=${date}-28T00:00:00Z`
    );
    if (!shared_with.some(({ id: value }) => value === viewerId)) {
      expect((await host.request.put(share, { headers })).status()).toBe(204);
      ownsShare = true;
    }

    const open = async (page: Page) => {
      await page.goto(space + "/meetings/");
      await page.getByRole("button").filter({ hasText: title }).press("Enter");
      const dialog = page.getByRole("dialog", { name: title, exact: true });
      await expect(dialog).toBeVisible();
      return dialog.locator("[data-meeting-notes]");
    };

    const panel = await open(host);
    await panel.locator("[data-edit-meeting-notes]").press("Enter");
    await panel.locator('[data-meeting-note-field="description"]').fill(description);
    await panel.locator('[data-meeting-note-field="agenda"]').fill(agenda);
    await panel.locator('[data-meeting-note-field="outcomes"]').fill(outcomes);
    await panel.locator("[data-add-meeting-action]").press("Enter");
    await panel.locator("[data-meeting-action-text]").fill(action);
    await panel.locator("[data-save-meeting-notes]").press("Enter");
    // Saved: the text alone would also be found in the field where it was written.
    await expect(panel.locator("[data-edit-meeting-notes]")).toBeVisible();
    await expect(panel.getByText(outcomes, { exact: true })).toBeVisible();

    const reloaded = await open(host);
    await expect(reloaded.getByText(description, { exact: true })).toBeVisible();
    await expect(reloaded.getByText(agenda, { exact: true })).toBeVisible();
    await reloaded.locator("[data-convert-meeting-action]").press("Enter");
    await expect(reloaded.locator("[data-meeting-task-title]")).toHaveValue(action);
    const createTask = reloaded.locator("[data-create-meeting-task]");
    await expect(createTask).toBeDisabled();
    const place = reloaded.getByRole("combobox", { name: copy("meetings.notes.destination"), exact: true });
    await expect(place).toBeFocused();
    await expect(createTask).toBeInViewport();
    await choose(host, place, destination.name);
    await expect(reloaded.locator("[data-meeting-task-description]")).toHaveValue("");
    await screen(host, "meeting-follow-up-preview");

    const [createdTask] = await Promise.all([
      host.waitForResponse((response) => {
        const path = new URL(response.url()).pathname;
        return path.startsWith(notes + "actions/") && path.endsWith("/task/") && response.request().method() === "POST";
      }),
      createTask.press("Enter"),
    ]);
    expect(createdTask.status(), await createdTask.text()).toBe(201);
    const { actions } = (await createdTask.json()) as { actions: { task: { id: string; ref: string } }[] };
    const task = actions[0].task;
    itemId = task.id;
    await expect(reloaded.getByRole("link", { name: task.ref, exact: true })).toHaveAttribute(
      "href",
      `${space}/browse/${task.ref}/`
    );
    const taskDetails = await get<{ name: string; description_html: string }>(host, itemBase + itemId + "/");
    expect(taskDetails.name).toBe(action);
    for (const privateText of [description, agenda, outcomes]) {
      expect(JSON.stringify(taskDetails)).not.toContain(privateText);
    }
    await screen(host, "meeting-notes-and-task");

    const shared = await open(viewer);
    await expect(shared.getByText(description, { exact: true })).toBeVisible();
    await expect(shared.getByText(outcomes, { exact: true })).toBeVisible();
    await expect(shared.locator("[data-edit-meeting-notes], [data-convert-meeting-action]")).toHaveCount(0);
    await expect(shared.getByText(copy("meetings.notes.task_created"), { exact: true })).toBeVisible();
    await expect(shared.getByRole("link", { name: task.ref, exact: true })).toHaveCount(0);
    await screen(viewer, "shared-meeting-notes");
  } finally {
    await Promise.all([
      made && host.request.delete(meeting, { headers }),
      itemId && host.request.delete(itemBase + itemId + "/", { headers }),
      ownsShare && host.request.delete(share, { headers }),
    ]);
  }
});
