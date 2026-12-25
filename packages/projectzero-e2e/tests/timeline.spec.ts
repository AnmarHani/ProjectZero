// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Locator, Page } from "@playwright/test";
import { intervalText } from "../../../apps/web/projectzero/timeline/interval";
import { choose, copy, expect, language, pickDay, planeCopy, screen, size, space, test, written } from "./helpers.js";

async function showTimeline(page: Page) {
  const label = planeCopy("common", "common.layout");
  const title = (layout: string) => planeCopy("work-item", `issue.layouts.${layout}`);
  if (size(page) === "phone") {
    await page.getByRole("button", { name: label, exact: true }).press("Enter");
    await page.getByRole("menuitem", { name: title("gantt"), exact: true }).press("Enter");
  } else {
    await page
      .getByRole("tablist", { name: label, exact: true })
      .getByRole("tab", { name: title("title.gantt"), exact: true })
      .press("Enter");
  }
  await expect(page.locator("#gantt-container")).toHaveAttribute("dir", "ltr");
}

async function center(locator: Locator) {
  await expect(locator).toBeInViewport();
  const box = await locator.boundingBox();
  if (!box) throw new Error("Missing timeline control");
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

async function drag(page: Page, from: Locator, to: number | Locator) {
  await from.hover();
  const start = await center(from);
  const end = typeof to === "number" ? { x: start.x + to, y: start.y } : await center(to);
  await page.mouse.move(start.x, start.y);
  await page.mouse.down();
  await page.mouse.move(end.x, end.y, { steps: 10 });
  await page.mouse.up();
}

test("schedule two work items, connect them and review the changed dates before saving", async ({ visit }, info) => {
  const page = await visit("manager");
  const phone = size(page) === "phone";
  const projects = `/api/workspaces${space}/projects/`;
  const choices = (await (await page.request.get(projects)).json()) as { identifier: string; id: string }[];
  const project = choices.find((row) => row.identifier === "ORC");
  if (!project) throw new Error("Cedar needs ORC for the timeline test");
  const items = `${projects}${project.id}/issues/`;
  const { id: person } = (await (await page.request.get("/api/users/me/")).json()) as { id: string };
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const today = await page.evaluate(() => new Date().toLocaleDateString("sv-SE"));
  const day = (offset: number) => new Date(Date.parse(today) + offset * 86400000).toISOString().slice(0, 10);
  const suffix = randomUUID().slice(0, 8);
  const created: string[] = [];
  async function create(name: string, start: number, end: number) {
    const response = await page.request.post(items, {
      headers,
      data: { name, assignee_ids: [person], priority: "urgent", start_date: day(start), target_date: day(end) },
    });
    expect(response.status()).toBe(201);
    const { id } = (await response.json()) as { id: string };
    created.push(id);
    return id;
  }
  const span = (start: number, end: number) =>
    written(intervalText({ start_date: day(start), target_date: day(end) }, language())!);
  const bar = (id: string) => page.locator(`[data-timeline-bar="${id}"]`);
  const dates = async (id: string, start: number, end: number) =>
    expect(bar(id)).toHaveAttribute("title", span(start, end));
  const successor = (language() === "ar" ? "نشر الخطة " : "Publish plan ") + suffix;
  try {
    const a = await create((language() === "ar" ? "كتابة الخطة " : "Draft plan ") + suffix, -3, -1);
    const b = await create(successor, 1, 3);
    const edge = page.locator(`[data-dependency-from="${a}"][data-dependency-to="${b}"]`);
    const edit = page.locator(`[data-timeline-edit="${a}"]`);
    await page.goto(`${space}/profile/${person}/assigned/`);
    await showTimeline(page);
    await dates(a, -3, -1);
    await dates(b, 1, 3);
    if (phone) {
      await edit.press("Enter");
      await choose(page, page.getByRole("combobox", { name: copy("timeline.target"), exact: true }), successor);
      await page.locator("[data-save-link]").press("Enter");
    } else {
      const scale = page.getByRole("combobox", { name: copy("timeline.scale"), exact: true });
      await choose(page, scale, copy("timeline.scale_week"));
      await page.locator("[data-zoom-in]").click();
      await expect(bar(a)).toHaveCSS("width", "180px");
      await page.locator("[data-zoom-out]").click();
      await expect(bar(a)).toHaveCSS("width", "120px");
      await page.locator("[data-timeline-today]").click();
      const chart = page.locator("#gantt-container");
      const left = await chart.evaluate((element) => element.scrollLeft);
      const area = await chart.boundingBox();
      if (!area) throw new Error("Missing timeline viewport");
      const y = (await center(bar(a))).y;
      // The names stand at the start of the line, so the days are free at its other end.
      const grab = language() === "ar" ? area.x + 132 : area.x + area.width - 52;
      await page.mouse.move(grab, y);
      await page.mouse.down();
      await page.mouse.move(grab - 80, y, { steps: 5 });
      await page.mouse.up();
      await expect.poll(() => chart.evaluate((element) => element.scrollLeft)).toBe(left + 80);
      await page.locator("[data-timeline-today]").click();
      await drag(page, bar(a), 40);
      await dates(a, -2, 0);
      await drag(page, page.locator(`[data-resize-start="${a}"]`), -40);
      await dates(a, -3, 0);
      await drag(page, page.locator(`[data-link-end="${a}"]`), page.locator(`[data-link-start="${b}"]`));
    }
    await expect(edge).toBeAttached();
    await dates(b, 1, 3);
    if (phone) {
      await edit.press("Enter");
      await pickDay(page, page.getByRole("button", { name: copy("timeline.end") }), day(1));
      await page.locator("[data-save-dates]").press("Enter");
    } else {
      await drag(page, page.locator(`[data-resize-end="${a}"]`), 40);
    }
    const review = page.getByRole("dialog").filter({ has: page.locator("[data-move-all]") });
    await expect(review.getByText(successor, { exact: true })).toBeVisible();
    await expect(review).toContainText(span(2, 4));
    await dates(b, 1, 3);
    await screen(page, "timeline-confirm");
    await review.locator("[data-move-all]").press("Enter");
    await expect(review).toBeHidden();
    await dates(a, -3, 1);
    await dates(b, 2, 4);
    await page.reload();
    await showTimeline(page);
    await dates(a, -3, 1);
    await dates(b, 2, 4);
    await expect(edge).toBeAttached();
    await page.locator("[data-timeline-fit]").click();
    await expect(bar(a)).toBeInViewport();
    await expect(bar(b)).toBeInViewport();
    await screen(page, "timeline-saved");
    await page.screenshot({ path: info.outputPath("timeline.png") });
  } finally {
    await Promise.all(
      created.map(async (id) => expect((await page.request.delete(items + id + "/", { headers })).ok()).toBe(true))
    );
  }
});
