// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { clockRangeText, clockText } from "../../../apps/web/projectzero/meetings/times";
import { copy, expect, language, planeCopy, screen, size, space, switchLayout, test, written } from "./helpers.js";

const projects = `/api/workspaces${space}/projects/`;
const readMeetings = "/api/pz/meetings/read/";
const joinUrl = "https://meet.example.org/cedar";

async function fixture(page: Page) {
  const response = await page.request.get(projects);
  expect(response.ok()).toBe(true);
  const project = ((await response.json()) as { id: string; identifier: string }[]).find(
    ({ identifier }) => identifier === "ORC"
  );
  if (!project) throw new Error("Cedar needs the Orchard project");
  const csrf = await page.request.get("/auth/get-csrf-token/");
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const user = await page.request.get("/api/users/me/");
  const { user_timezone } = (await user.json()) as { user_timezone?: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const api = `${projects}${project.id}/issues/`;
  const url = `${space}/projects/${project.id}/issues/`;
  const preferences = `${projects}${project.id}/user-properties/`;
  const { display_filters } = (await (await page.request.get(preferences)).json()) as { display_filters: object };
  // The app keeps the layout for the person, and other scenarios look for a list.
  const restore = () => page.request.patch(preferences, { headers, data: { display_filters } });
  return { api, headers, url, restore, zone: user_timezone || "UTC" };
}

test("create a meeting on a project calendar day and reset its form when creating more", async ({ visit }) => {
  const page = await visit("manager");
  const { api, headers, url, restore, zone } = await fixture(page);
  const now = await page.evaluate(() => new Date());
  const date = new Date(now.toISOString().slice(0, 7) + "-10T12:07:00Z");
  date.setUTCDate(10 + ((8 - date.getUTCDay()) % 7));
  // Keep the default start away from midnight so the dates have the same day in Cedar's time zone.
  await page.clock.setFixedTime(new Date(now.toISOString().slice(0, 10) + "T12:07:00Z"));
  const day = date.toISOString().slice(0, 10);
  const number = date.getUTCDate();
  const created: string[] = [];
  const title = "Calendar meeting " + randomUUID().slice(0, 8);
  const writes = new Set<string>();
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (request.method() === "PUT" && /^\/api\/pz\/items\/[^/]+\/meeting\/$/.test(path)) writes.add(path);
  });
  try {
    await page.goto(url);
    await switchLayout(page, "calendar");
    const addLabel = planeCopy("work-item", "issue.add.label");
    if (size(page) === "phone") {
      await page.getByRole("button", { name: new RegExp(`^${number}(?: |$)`) }).click();
      await page.getByRole("button", { name: addLabel, exact: true }).click();
    } else {
      const tile = page
        .locator("div.group.relative.h-full")
        .filter({ has: page.getByText(String(number), { exact: true }) });
      await tile.getByRole("button", { name: addLabel, exact: true }).click();
    }
    await page.getByRole("menuitem", { name: copy("meetings.window.title"), exact: true }).click();
    const dialog = page.getByRole("dialog").filter({ has: page.locator('input[name="name"]') });
    const meetingTab = dialog.getByRole("tab", { name: copy("meetings.window.meeting"), exact: true });
    const taskTab = dialog.getByRole("tab", { name: copy("meetings.window.work_item"), exact: true });
    const form = dialog.getByRole("region", { name: copy("meetings.panel.title"), exact: true });
    const itemName = dialog.locator('input[name="name"]');
    const place = form.locator('input[id$="-place"]');
    await expect(dialog).toHaveAccessibleName(copy("meetings.window.title"));
    await expect(meetingTab).toHaveAttribute("aria-selected", "true");
    await expect(dialog.getByTestId("create-work-item-start-date-select")).toBeDisabled();
    await expect(dialog.getByTestId("create-work-item-due-date-select")).toBeDisabled();
    await itemName.fill(title);
    await form.locator('[id$="-ends"] [aria-haspopup="listbox"]').click();
    const timeSearch = page.locator('input[role="combobox"]:visible');
    await timeSearch.fill("00:00");
    await timeSearch.press("Enter");
    await dialog.locator('button[type="submit"]').click();
    await expect(form.getByText(copy("meetings.edit.error.ends_before_start"), { exact: true })).toBeVisible();
    await place.fill("Discarded room");
    await taskTab.click();
    await expect(form).toHaveCount(0);
    await expect(dialog.getByTestId("create-work-item-start-date-select")).toBeEnabled();
    await meetingTab.click();
    await expect(place).toHaveValue("");
    await place.fill("Cedar Hall");
    await screen(page, "project-meeting-create");
    const createMore = dialog.getByRole("switch", { name: planeCopy("common", "create_more"), exact: true });
    await createMore.click();

    const submit = async (name: string) => {
      await itemName.fill(name);
      const [response] = await Promise.all([
        page.waitForResponse((r) => new URL(r.url()).pathname === api && r.request().method() === "POST"),
        dialog.locator('button[type="submit"]').click(),
      ]);
      expect(response.status()).toBe(201);
      const { id } = (await response.json()) as { id: string };
      created.push(id);
      return { id, data: response.request().postDataJSON() as { target_date: string } };
    };

    const saveMeeting = async (name: string) => {
      const sent = page.waitForResponse(
        (r) => r.request().method() === "PUT" && /^\/api\/pz\/items\/[^/]+\/meeting\/$/.test(new URL(r.url()).pathname)
      );
      const item = await submit(name);
      expect(item.data.target_date).toBe(day);
      const response = await sent;
      expect(new URL(response.url()).pathname).toBe(`/api/pz/items/${item.id}/meeting/`);
      expect(response.ok()).toBe(true);
      const meeting = (await response.json()) as { starts_at: string; ends_at: string; place: string };
      expect(
        new Intl.DateTimeFormat("en-CA", { timeZone: zone, dateStyle: "short" }).format(new Date(meeting.starts_at))
      ).toBe(day);
      expect(Date.parse(meeting.ends_at) - Date.parse(meeting.starts_at)).toBe(30 * 60 * 1000);
      expect(meeting.place).toBe(name === title ? "Cedar Hall" : "");
      await expect(itemName).toHaveValue("");
      await expect(place).toHaveValue("");
      await expect(meetingTab).toHaveAttribute("aria-selected", "true");
      if (size(page) === "phone")
        await expect(page.getByRole("dialog", { name: planeCopy("common", "success"), exact: true })).toHaveCount(0);
    };
    await saveMeeting(title);
    await saveMeeting(title + " again");

    await taskTab.click();
    await createMore.click();
    const task = await submit(title + " task");
    await expect(dialog).toBeHidden();
    expect(writes.has(`/api/pz/items/${task.id}/meeting/`)).toBe(false);
    await page.goto(`${url}${created[0]}/`);
    await expect(page.getByText("Cedar Hall", { exact: true }).filter({ visible: true }).first()).toBeVisible();
  } finally {
    await Promise.all([restore(), ...created.map((id) => page.request.delete(api + id + "/", { headers }))]);
  }
});

test("project layouts show meeting times and a separate Join link", async ({ visit }) => {
  const page = await visit("manager");
  const { api, headers, url, restore, zone } = await fixture(page);
  const currentMonth = await page.evaluate(() => new Date().toLocaleDateString("sv-SE").slice(0, 7));
  const date = new Date(currentMonth + "-10T12:00:00Z");
  date.setUTCDate(10 + ((8 - date.getUTCDay()) % 7));
  const day = date.toISOString().slice(0, 10);
  const suffix = randomUUID().slice(0, 8);
  const name = "Project appointment " + suffix;
  const taskName = "Project task " + suffix;
  const created: string[] = [];
  const add = async (title: string) => {
    const response = await page.request.post(api, {
      headers,
      data: { name: title, start_date: day, target_date: day },
    });
    expect(response.status()).toBe(201);
    const { id } = (await response.json()) as { id: string };
    created.push(id);
    return id;
  };
  try {
    const meeting = await add(name);
    const task = await add(taskName);
    const starts = date.toISOString();
    const ends = new Date(date.getTime() + 30 * 60 * 1000).toISOString();
    const response = await page.request.put(`/api/pz/items/${meeting}/meeting/`, {
      headers,
      data: { starts_at: starts, ends_at: ends, join_url: joinUrl },
    });
    expect(response.ok()).toBe(true);
    const start = written(clockText(starts, language(), zone));
    const time = written(clockRangeText(starts, ends, language(), zone));
    const batches: string[][] = [];
    page.on("request", (request) => {
      if (new URL(request.url()).pathname === readMeetings) {
        batches.push((request.postDataJSON() as { ids: string[] }).ids);
      }
    });
    await page.goto(url);
    const checkLayout = async (layout: "list" | "kanban" | "spreadsheet", selector: string) => {
      await switchLayout(page, layout);
      const row = page
        .locator(selector)
        .filter({ has: page.getByText(name, { exact: true }) })
        .filter({ visible: true });
      const ordinary = page
        .locator(selector)
        .filter({ has: page.getByText(taskName, { exact: true }) })
        .filter({ visible: true });
      await expect(row.getByText(time).first()).toBeVisible();
      await expect(ordinary).toBeVisible();
      await expect(ordinary.getByRole("link", { name: copy("meetings.panel.join"), exact: true })).toHaveCount(0);
      return row;
    };
    await checkLayout("list", '[class~="group/list-block"]');
    const boardRow = await checkLayout("kanban", '[class~="group/kanban-block"]');
    const joinRow = size(page) === "phone" ? boardRow : await checkLayout("spreadsheet", "tr");
    const join = joinRow.getByRole("link", { name: copy("meetings.panel.join"), exact: true });
    await expect(join).toHaveAttribute("href", joinUrl);
    await page.context().route(joinUrl, (route) => route.fulfill({ body: "Cedar meeting" }));
    const before = page.url();
    const [tab] = await Promise.all([page.waitForEvent("popup"), join.click()]);
    await expect(tab).toHaveURL(joinUrl);
    await expect(page).toHaveURL(before);
    await tab.close();
    expect(batches.filter((batch) => batch.includes(meeting))).toHaveLength(1);
    expect(batches.some((batch) => batch.includes(meeting) && batch.includes(task))).toBe(true);

    await switchLayout(page, "calendar");
    if (size(page) === "phone") {
      await page.getByRole("button", { name: new RegExp(`^${date.getUTCDate()}(?: |$)`) }).click();
    }
    const block = page.locator(`[id="issue-${meeting}"]`).filter({ visible: true });
    await expect(block).toContainText(start);
    await expect(block.getByText(name, { exact: true })).toBeVisible();
    await expect(page.locator(`[id="issue-${task}"]`).filter({ visible: true })).not.toContainText(start);
    await screen(page, "project-meetings-calendar");
  } finally {
    await Promise.all([restore(), ...created.map((id) => page.request.delete(api + id + "/", { headers }))]);
  }
});
