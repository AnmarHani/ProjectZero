// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Locator, Page } from "@playwright/test";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

type Item = { id: string; name: string; sequence_id: number };
type Entry = { id: string; item_id: string; running: boolean; minutes: number; paused_at: string | null };

const post = (page: Page, path: string) =>
  page.waitForResponse(
    (response) => new URL(response.url()).pathname === path && response.request().method() === "POST"
  );

test("start two task timers and control them independently from the header and week", async ({ visit }, info) => {
  test.skip(
    !["chromium-desktop", "chromium-phone-ar"].includes(info.project.name),
    "Desktop keyboard and Arabic touch"
  );

  const page = await visit("manager");
  const phone = size(page) === "phone";
  const projectsUrl = `/api/workspaces${space}/projects/`;
  const projects = await page.request.get(projectsUrl);
  expect(projects.ok()).toBe(true);
  const project = ((await projects.json()) as { identifier: string; id: string }[]).find(
    ({ identifier }) => identifier === "ORC"
  );
  if (!project) throw new Error("Cedar needs the Orchard project");
  const projectUrl = `${projectsUrl}${project.id}/`;
  const itemsUrl = `${projectUrl}issues/`;
  const projectSettings = await page.request.get(projectUrl);
  expect(projectSettings.ok()).toBe(true);
  const { is_time_tracking_enabled: tracking } = (await projectSettings.json()) as {
    is_time_tracking_enabled: boolean;
  };
  expect(typeof tracking).toBe("boolean");
  const { id: person } = (await (await page.request.get("/api/users/me/")).json()) as { id: string };
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const suffix = Date.now().toString(36);
  const items: Item[] = [];

  const setTracking = async (enabled: boolean) => {
    const response = await page.request.patch(projectUrl, { headers, data: { is_time_tracking_enabled: enabled } });
    expect(response.ok()).toBe(true);
  };
  const createAndStart = async (title: string) => {
    const response = await page.request.post(itemsUrl, { headers, data: { name: `${title} ${suffix}` } });
    expect(response.status()).toBe(201);
    const item = (await response.json()) as Item;
    items.push(item);
    await page.goto(`${space}/browse/ORC-${item.sequence_id}/`);
    const start = button(page, "time.panel.start");
    await expect(start).toHaveCount(1);
    if (phone && items.length === 1) {
      await start.scrollIntoViewIfNeeded();
      await page.screenshot({ path: info.outputPath("task-time-panel.png"), animations: "disabled" });
    }
    const [started] = await Promise.all([post(page, `/api/pz/items/${item.id}/time/timer/`), start.click()]);
    expect(started.status()).toBe(201);
    const timer = (await started.json()) as { entry: Entry; stopped: Entry | null };
    expect(timer.stopped).toBeNull();
    expect(timer.entry.running).toBe(true);
    return { item, entry: timer.entry };
  };

  try {
    if (!tracking) await setTracking(true);
    const first = await createAndStart(language() === "ar" ? "تحضير الجرد" : "Prepare inventory");
    const second = await createAndStart(language() === "ar" ? "مراجعة الجرد" : "Review inventory");
    await page.goto(`${space}/profile/${person}/time/`);

    const menu = page.getByRole("button", { name: new RegExp(copy("time.bar.title")) });
    const dialog = page.getByRole("dialog", { name: copy("time.bar.title"), exact: true });
    const counts = (running: number, paused: number) =>
      copy("time.bar.counts").replace("{running}", String(running)).replace("{paused}", String(paused));
    await expect(menu).toHaveAccessibleName(`${copy("time.bar.title")}, ${counts(2, 0)}`);
    const firstWeekRow = page.getByRole("rowheader", { name: new RegExp(first.item.name) });
    const secondWeekRow = page.getByRole("rowheader", { name: new RegExp(second.item.name) });
    await expect(firstWeekRow).toContainText(copy("time.panel.running_mark"));
    await expect(secondWeekRow).toContainText(copy("time.panel.running_mark"));

    if (phone) {
      await menu.tap();
    } else {
      await menu.hover();
      await expect(dialog).toBeVisible();
      await menu.click();
      await page.mouse.move(10, page.viewportSize()!.height - 10);
    }
    await expect(dialog).toBeInViewport();
    await expect(dialog.getByText(copy("time.bar.overlap"))).toBeVisible();
    const group = (item: Item) => dialog.getByRole("group", { name: new RegExp(item.name) });
    const firstTimer = group(first.item);
    const secondTimer = group(second.item);
    const control = async (timer: Locator, action: "pause" | "resume" | "stop", entry: Entry) => {
      const [updated] = await Promise.all([
        post(page, `/api/pz/time/timer/${action}/`),
        button(timer, `time.bar.${action}`).click(),
      ]);
      expect(updated.status()).toBe(200);
      expect(updated.request().postDataJSON()).toEqual({ entry_id: entry.id });
      return (await updated.json()) as Entry;
    };

    expect((await control(firstTimer, "pause", first.entry)).paused_at).not.toBeNull();
    await expect(firstTimer).toContainText(copy("time.panel.paused_mark"));
    await expect(menu).toHaveAccessibleName(`${copy("time.bar.title")}, ${counts(1, 1)}`);
    await expect(firstWeekRow).toContainText(copy("time.panel.paused_mark"));
    await expect(secondWeekRow).toContainText(copy("time.panel.running_mark"));
    const clockText = /^\d{2}:\d{2}:\d{2}$/;
    const firstClock = firstTimer.getByText(clockText);
    const secondClock = secondTimer.getByText(clockText);
    const frozen = await firstClock.innerText();
    const ticking = await secondClock.innerText();
    await expect.poll(() => secondClock.innerText()).not.toBe(ticking);
    await expect(firstClock).toHaveText(frozen);
    await screen(page, "independent-task-timers");
    await page.screenshot({ path: info.outputPath("independent-task-timers.png") });

    expect((await control(secondTimer, "pause", second.entry)).paused_at).not.toBeNull();
    await expect(menu).toHaveAccessibleName(`${copy("time.bar.title")}, ${counts(0, 2)}`);
    await expect(menu).toHaveText("0");
    expect((await control(secondTimer, "resume", second.entry)).running).toBe(true);
    await expect(menu).toHaveText("1");
    expect((await control(firstTimer, "resume", first.entry)).running).toBe(true);
    await expect(menu).toHaveText("2");
    await expect(firstWeekRow).toContainText(copy("time.panel.running_mark"));
    const finished = await control(firstTimer, "stop", first.entry);
    expect(finished.minutes).toBeGreaterThan(0);
    await expect(firstTimer).toHaveCount(0);
    await expect(firstWeekRow).not.toContainText(copy("time.panel.running_mark"));
    await expect(secondWeekRow).toContainText(copy("time.panel.running_mark"));

    if (!phone) {
      await button(secondTimer, "time.bar.stop").focus();
      await page.keyboard.press("Escape");
      await expect(dialog).toBeHidden();
      await expect(menu).toBeFocused();
      await menu.press("Enter");
      await expect(dialog).toBeVisible();
      await page.getByText(copy("time.week.where"), { exact: true }).click();
      await expect(dialog).toBeHidden();
      await menu.press("Space");
      await expect(dialog).toBeVisible();
    }
    await control(secondTimer, "stop", second.entry);
    await expect(menu).toHaveCount(0);
    await expect(secondWeekRow).not.toContainText(copy("time.panel.running_mark"));
  } finally {
    const cleanup = await Promise.allSettled(
      items.map(async (item) => {
        const response = await page.request.get(`/api/pz/items/${item.id}/time/`);
        expect(response.ok()).toBe(true);
        const { entries } = (await response.json()) as { entries: Entry[] };
        await Promise.all(
          entries.map(async ({ id }) => {
            expect((await page.request.delete(`/api/pz/time/entries/${id}/`, { headers })).status()).toBe(204);
          })
        );
        expect((await page.request.delete(`${itemsUrl}${item.id}/`, { headers })).ok()).toBe(true);
      })
    );
    if (!tracking) await setTracking(false);
    expect(
      cleanup.filter((result) => result.status === "rejected"),
      "Remove the timer fixtures"
    ).toEqual([]);
  }
});
