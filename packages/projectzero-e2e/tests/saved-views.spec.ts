// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

const root = "/api/workspaces/cedar/";

async function writer(page: Page) {
  const csrf = await page.request.get("/auth/get-csrf-token/");
  expect(csrf.ok()).toBe(true);
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async (method: "POST" | "PATCH" | "PUT" | "DELETE", path: string, data?: object) => {
    const response = await page.request.fetch(path, { method, headers, data });
    expect(response.ok(), `${method} ${path} returned ${response.status()}`).toBe(true);
    return response;
  };
}

test("taking back a saved view leaves the reader's project meeting available", async ({ visit }) => {
  const manager = await visit("manager");
  const reader = await visit("viewer");
  const write = await writer(manager);
  const projects = (await (await manager.request.get(root + "projects/")).json()) as {
    identifier: string;
    id: string;
  }[];
  const orchard = projects.find((project) => project.identifier === "ORC");
  expect(orchard).toBeDefined();
  const { id: person } = (await (await reader.request.get("/api/users/me/")).json()) as { id: string };
  const suffix = randomUUID().slice(0, 8);
  const name = "Review " + suffix;
  const guest = "Attendee " + suffix;
  const items = root + `projects/${orchard!.id}/issues/`;
  const item = (await (await write("POST", items, { name })).json()) as { id: string; sequence_id: number };
  const meeting = `/api/pz/items/${item.id}/meeting/`;
  const views = root + "views/";
  let detail: string | undefined;
  try {
    const starts = new Date(Date.now() + 86_400_000);
    starts.setUTCSeconds(0, 0);
    const booked = await write("PUT", meeting, {
      starts_at: starts.toISOString(),
      ends_at: new Date(starts.getTime() + 30 * 60_000).toISOString(),
      join_url: "https://meet.example.org/review",
      people: [{ name: guest }],
    });
    // The room edit must leave a concurrent link change and the existing guest intact.
    const address = space + "/browse/ORC-" + item.sequence_id;
    const newLink = "https://meet.example.org/change/" + suffix;
    const place = "Room " + suffix;
    await manager.goto(address);
    const editor = button(manager, "meetings.panel.title").first().locator("..");
    await editor.getByRole("button", { name: language() === "ar" ? "تعديل" : "Edit", exact: true }).click();
    await editor.getByRole("textbox", { name: copy("meetings.panel.place"), exact: true }).fill(place);
    await write("PUT", meeting, { join_url: newLink });
    const [moved] = await Promise.all([
      manager.waitForResponse((r) => r.request().method() === "PUT" && new URL(r.url()).pathname === meeting),
      button(editor, "meetings.edit.save").click(),
    ]);
    expect(moved.request().postDataJSON()).toEqual({ place });
    expect(await moved.json()).toEqual({ ...(await booked.json()), join_url: newLink, place });
    await expect(editor.getByRole("link", { name: copy("meetings.panel.join") })).toHaveAttribute("href", newLink);

    // The API's default layout is a list. Workspace views must still render their rows.
    const title = "Daily review " + suffix;
    const created = await write("POST", views, {
      name: title,
      rich_filters: { and: [{ [`customproperty_${randomUUID()}__exact`]: "unavailable" }] },
    });
    const { id } = (await created.json()) as { id: string };
    detail = views + id + "/";
    expect((await reader.request.get(detail)).status()).toBe(404);
    await write("PATCH", detail, { pz: { sharing: "audience", audience: [{ kind: "person", id: person }] } });
    await reader.goto(space + "/workspace-views/" + id);
    await expect(reader.getByText(copy("views.limited"), { exact: true })).toBeVisible();
    await expect(reader.getByText(name, { exact: true }).first()).toBeVisible();
    await screen(reader, "shared-view");

    await write("PATCH", detail, { pz: { sharing: "private" } });
    await reader.reload();
    await expect(reader.getByText(copy("views.closed_hint"), { exact: true })).toBeVisible();
    await expect(reader.getByText(name, { exact: true })).toHaveCount(0);
    await expect(reader.getByText(title, { exact: true })).toHaveCount(0);
    await screen(reader, "revoked-view");

    // The attendee has no questionnaire answers. Both the appointment and its guest must render.
    await reader.goto(address);
    const section = button(reader, "meetings.panel.title").first().locator("..");
    await expect(section.getByText(guest, { exact: true })).toBeVisible();
    await expect(section.getByText(place, { exact: true })).toBeVisible();
    await expect(section.getByRole("link", { name: copy("meetings.panel.join") })).toHaveAttribute("href", newLink);
    await expect(section.getByText(copy("meetings.panel.answers"), { exact: true })).toHaveCount(0);
    await expect(section.getByRole("textbox")).toHaveCount(0);
    await section.scrollIntoViewIfNeeded();
    await screen(reader, "read-only-meeting");
  } finally {
    try {
      if (detail) await write("DELETE", detail);
    } finally {
      await write("DELETE", items + item.id + "/");
    }
  }
});
