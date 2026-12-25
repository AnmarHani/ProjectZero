// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, openAssistant, screen, space, test } from "./helpers.js";

const workspace = `/api/workspaces${space}/`;
const proposals = [
  "Call the print shop about the late boxes",
  "Collect banner sizes for the fair",
  "Book the van for Thursday",
  "Send the price list to Omar",
  "Renew the domain",
];

type WorkItem = { id: string; name: string; state__group: string };
type Result = { n: number; state: string; thing: { id: string; ref: string; link: string } };

async function get<T>(page: Page, path: string): Promise<T> {
  const response = await page.request.get(path);
  expect(response.ok(), `${path} returned ${response.status()}`).toBe(true);
  return (await response.json()) as T;
}

test("a project member confirms four edited proposals and can recover the results in another tab", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("member");
  const projects = await get<{ id: string; identifier: string; name: string }[]>(page, workspace + "projects/");
  const orchard = projects.find(({ identifier }) => identifier === "ORC");
  expect(orchard).toBeDefined();
  const projectUrl = `${space}/projects/${orchard!.id}/issues/`;
  const items = `${workspace}projects/${orchard!.id}/issues/`;
  const list = async () => (await get<{ results: WorkItem[] }>(page, items + "?per_page=100&sub_issue=true")).results;
  const originalItems = new Set((await list()).map(({ id }) => id));
  const createdItems = async () => (await list()).filter(({ id }) => !originalItems.has(id));
  const stickies = () => get<{ results: { id: string; description_html: string }[] }>(page, workspace + "stickies/");
  const originalStickies = (await stickies()).results;
  expect(originalStickies).toHaveLength(5);

  await page.goto(projectUrl);
  const main = page.getByRole("main");
  await expect(main.getByText("Seed inventory 1", { exact: true })).toBeVisible();
  const panel = await openAssistant(page);
  const prompt = arabic
    ? "خذ كل ملاحظاتي اللاصقة ورتّبها كمهام منظمة، وضع أول اثنتين قيد التنفيذ، وأكمل آخر اثنتين"
    : "take all my stickies and organize it as organized tasks for example, and put the first two as on progress. and complete the last two";
  const field = panel.getByRole("textbox", { name: copy("assistant.field"), exact: true });
  await field.fill(prompt);
  await field.press("Enter");
  await button(panel, "assistant.review").press("Enter");

  const plan = page.getByRole("dialog").filter({ has: page.getByRole("list", { name: copy("assistant.plan") }) });
  const rows = plan.getByRole("list", { name: copy("assistant.plan"), exact: true }).getByRole("listitem");
  await expect(rows).toHaveCount(proposals.length);
  await Promise.all(
    proposals.flatMap((title, index) => [
      expect(rows.nth(index).getByText(title, { exact: true })).toBeVisible(),
      expect(rows.nth(index).getByRole("checkbox")).toBeChecked(),
    ])
  );
  const readers = arabic
    ? /سيتمكن أعضاء .*Orchard.* من قراءة عناصر العمل هذه/
    : /The .*members? of Orchard will be able to read these work items/;
  await expect(plan.getByText(readers)).toBeVisible();

  const first = rows.first().getByRole("checkbox");
  const second = rows.nth(1).getByRole("checkbox");
  const third = rows.nth(2).getByRole("checkbox");
  await first.press("ArrowDown");
  await expect(second).toBeFocused();
  await second.press("ArrowDown");
  await expect(third).toBeFocused();
  await third.press("Space");
  await expect(third).not.toBeChecked();
  await expect(plan.getByRole("checkbox", { name: copy("assistant.window.select_all"), exact: true })).toHaveAttribute(
    "aria-checked",
    "mixed"
  );
  const selected = copy("assistant.window.selected").replace("{count}", "4").replace("{of}", "5");
  await expect(plan.locator('[aria-live="polite"]').filter({ hasText: selected })).toBeVisible();

  const renamed = proposals[0] + " " + randomUUID().slice(0, 8);
  await first.press("Enter");
  const title = rows.first().getByRole("textbox", { name: copy("assistant.window.title_field"), exact: true });
  await expect(title).toBeFocused();
  await title.fill(renamed);
  await title.press("Escape");
  await expect(first).toBeFocused();
  await expect(rows.first().getByText(renamed, { exact: true })).toBeVisible();
  expect(await createdItems()).toEqual([]);
  await screen(page, "assistant-project-confirm");

  try {
    const [confirmed] = await Promise.all([
      page.waitForResponse(
        (response) =>
          response.request().method() === "POST" && new URL(response.url()).pathname === "/api/pz/assistant/run/"
      ),
      plan.getByRole("button", { name: arabic ? "تأكيد 4 إجراءات" : "Confirm 4 actions", exact: true }).press("Enter"),
    ]);
    expect(confirmed.ok()).toBe(true);
    const run = (await confirmed.json()) as { id: string; results: Result[] };
    expect(run.results.map(({ n, state }) => [n, state])).toEqual([
      [1, "done"],
      [2, "done"],
      [4, "done"],
      [5, "done"],
    ]);
    const done = copy("assistant.window.done_all").replace("{done}", "4");
    await expect(plan.getByRole("status").filter({ hasText: done })).toHaveText(done);
    await expect(rows.nth(2).getByText(copy("assistant.window.not_checked"), { exact: true })).toBeVisible();

    const created = await createdItems();
    expect(created).toHaveLength(4);
    expect(Object.fromEntries(created.map((item) => [item.name, item["state__group"]]))).toEqual({
      [renamed]: "started",
      [proposals[1]]: "started",
      [proposals[3]]: "completed",
      [proposals[4]]: "completed",
    });
    expect((await stickies()).results).toEqual(originalStickies);
    await page.keyboard.press("Escape");
    await expect(plan).toBeHidden();
    await field.press("Escape");
    await expect(panel).toBeHidden();
    await expect(main.getByText(renamed, { exact: true })).toBeVisible();

    const secondTab = await page.context().newPage();
    try {
      await secondTab.goto(projectUrl);
      const reopened = await openAssistant(secondTab);
      const offer = reopened.locator("[data-latest-run]");
      await expect(offer).toBeVisible();
      await button(offer, "assistant.recovery.show").press("Enter");
      const recovered = offer.getByRole("list", { name: copy("assistant.results"), exact: true });
      await expect(recovered.getByRole("listitem")).toHaveCount(4);
      await Promise.all(
        run.results.map(({ thing }) =>
          expect(recovered.getByRole("link", { name: thing.ref, exact: true })).toHaveAttribute("href", thing.link)
        )
      );
      await screen(secondTab, "assistant-project-recovery");
    } finally {
      await secondTab.close();
    }
  } finally {
    const remaining = await createdItems();
    if (remaining.length) {
      const { csrf_token } = await get<{ csrf_token: string }>(page, "/auth/get-csrf-token/");
      await Promise.all(
        remaining.map(async ({ id }) => {
          const response = await page.request.delete(items + id + "/", {
            headers: { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin },
          });
          expect(response.status()).toBe(204);
        })
      );
    }
  }
});
