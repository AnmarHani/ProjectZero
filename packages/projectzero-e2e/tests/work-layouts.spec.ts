// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { copy, expect, planeCopy, screen, size, space, test } from "./helpers.js";

const api = `/api/workspaces${space}/`;
type Fixture = { person: string; title: string; meeting: string; undated: string; date: string };
type Layout = "list" | "kanban" | "calendar" | "spreadsheet" | "gantt";

async function exercise(page: Page, data: Fixture, assigned: boolean) {
  const { person, title, meeting, undated, date } = data;
  const url = assigned ? `/profile/${person}/assigned/` : "/workspace-views/all-issues/";
  const endpoint = assigned ? api + `user-issues/${person}/` : api + "issues/";
  const mobile = size(page) === "phone";
  const label = planeCopy("common", "common.layout");
  const nameOf = (layout: string) => planeCopy("work-item", `issue.layouts.${layout}`);
  const switchTo = async (layout: Layout) => {
    const select = async () => {
      if (mobile) {
        await page.getByRole("button", { name: label, exact: true }).press("Enter");
        await page.getByRole("menuitem", { name: nameOf(layout), exact: true }).press("Enter");
      } else {
        await page
          .getByRole("tablist", { name: label, exact: true })
          .getByRole("tab", { name: nameOf(`title.${layout}`), exact: true })
          .press("Enter");
      }
    };
    const [response] = await Promise.all([
      page.waitForResponse((r) => {
        const { pathname, searchParams } = new URL(r.url());
        return (
          pathname === endpoint &&
          searchParams.get("layout") === (layout === "gantt" ? "gantt_chart" : layout) &&
          !searchParams.has("no_due_date")
        );
      }),
      select(),
    ]);
    expect(response.ok(), response.url()).toBe(true);
    const params = new URL(response.url()).searchParams;
    expect(params.get("assignees")).toBe(assigned ? person : null);
    expect(params.get("exclude_meetings")).toBe(assigned && layout === "calendar" ? "1" : null);
    if (layout === "kanban") expect(params.get("group_by")).toBeTruthy();
    if (layout === "calendar") {
      expect(params.get("group_by")).toBe("target_date");
      if (mobile)
        await page.getByRole("button", { name: new RegExp("^" + Number(date.slice(-2)) + "(?: |$)") }).press("Enter");
    }
    await expect(page.getByText(title, { exact: true }).filter({ visible: true }).first()).toBeVisible();
  };

  await page.goto(space + url);
  await expect(page.getByText(title, { exact: true }).filter({ visible: true }).first()).toBeVisible();
  // The defaults are List on the profile and Table on All work items. Exercise each explicitly, too.
  await switchTo("kanban");
  await switchTo("list");
  await switchTo("spreadsheet");
  await switchTo("gantt");
  await screen(page, assigned ? "assigned-gantt" : "all-gantt");
  await switchTo("calendar");
  const summary = page.locator("summary").filter({ hasText: copy("assistant.window.no_due_date") });
  await summary.press("Enter");
  await expect(page.getByRole("link", { name: new RegExp(undated) })).toBeVisible();
  await summary.press("Enter");

  const shared = page.getByRole("checkbox", { name: copy("calendar.show_shared"), exact: true });
  if (assigned) {
    const appointment = page.getByRole("button", { name: new RegExp(meeting) });
    await expect(appointment).toBeVisible();
    await expect(page.getByText(meeting, { exact: true }).filter({ visible: true })).toHaveCount(1);
    await expect(shared).not.toBeChecked();
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          new URL(r.url()).pathname === "/api/pz/meetings/assigned/" &&
          new URL(r.url()).searchParams.get("shared") === "1"
      ),
      shared.press("Space"),
    ]);
    expect(response.ok()).toBe(true);
    await expect(shared).toBeChecked();
    await expect(appointment).toBeVisible();
    await expect(page.getByText(meeting, { exact: true }).filter({ visible: true })).toHaveCount(1);
  } else await expect(shared).toHaveCount(0);
  await screen(page, assigned ? "assigned-calendar" : "all-calendar");
}

test("All work items and Assigned show all five layouts and the calendar keeps undated work", async ({ visit }) => {
  const page = await visit("manager");
  const projects = (await (await page.request.get(api + "projects/")).json()) as { identifier: string; id: string }[];
  const project = projects.find((row) => row.identifier === "ORC");
  expect(project).toBeDefined();
  const items = api + `projects/${project!.id}/issues/`;
  const { id: person } = (await (await page.request.get("/api/users/me/")).json()) as { id: string };
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const suffix = randomUUID().slice(0, 8);
  // The first full Monday after the 9th is present even when weekends are hidden.
  const starts = new Date(
    (await page.evaluate(() => new Date().toLocaleDateString("sv-SE"))).slice(0, 7) + "-10T09:00:00Z"
  );
  starts.setUTCDate(10 + ((8 - starts.getUTCDay()) % 7));
  const date = starts.toISOString().slice(0, 10);
  const fixture = {
    person,
    date,
    title: "Prepare " + suffix,
    meeting: "Appointment " + suffix,
    undated: "Backlog " + suffix,
  };
  const created: string[] = [];
  const create = async (name: string, dated: boolean) => {
    const response = await page.request.post(items, {
      headers,
      data: { name, assignee_ids: [person], priority: "urgent", ...(dated && { target_date: date, start_date: date }) },
    });
    expect(response.status()).toBe(201);
    const { id } = (await response.json()) as { id: string };
    created.push(id);
    return id;
  };
  try {
    const meeting = await create(fixture.meeting, true);
    const response = await page.request.put(`/api/pz/items/${meeting}/meeting/`, {
      headers,
      data: {
        starts_at: starts.toISOString(),
        ends_at: new Date(starts.getTime() + 1800000).toISOString(),
        join_url: "https://meet.example.org/cedar",
        people: [{ name: "Guest " + suffix }],
      },
    });
    expect(response.ok()).toBe(true);
    await create(fixture.undated, false);
    await create(fixture.title, true);
    await exercise(page, fixture, false);
    await exercise(page, fixture, true);
  } finally {
    await Promise.all(
      created.map(async (id) => expect((await page.request.delete(items + id + "/", { headers })).ok()).toBe(true))
    );
  }
});
