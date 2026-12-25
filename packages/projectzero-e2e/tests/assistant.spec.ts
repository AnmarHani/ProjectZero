// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Locator, Page } from "@playwright/test";
import { button, copy, expect, language, openAssistant, screen, space, test } from "./helpers.js";

const workspace = `/api/workspaces${space}/`;
const tasks = "/api/pz/me/personal-tasks/";
const titles = ["Book van", "Call print shop", "Draft agenda"];

type Task = { id: string; title: string; notes: string; done_at: string | null };
type Sticky = { id: string; description_html: string };
type Issue = { id: string; name: string };

async function get<T>(page: Page, path: string): Promise<T> {
  const response = await page.request.get(path);
  expect(response.ok(), `${path} returned ${response.status()}`).toBe(true);
  return (await response.json()) as T;
}

async function remove(page: Page, path: string) {
  const { csrf_token } = await get<{ csrf_token: string }>(page, "/auth/get-csrf-token/");
  const response = await page.request.delete(path, {
    headers: { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin },
  });
  expect(response.status()).toBe(204);
}

async function ask(panel: Locator, text: string) {
  await panel.getByRole("textbox", { name: copy("assistant.field"), exact: true }).fill(text);
  await button(panel, "assistant.send").press("Enter");
}

function conversation(panel: Locator) {
  return panel.getByRole("log", { name: copy("assistant.conversation"), exact: true });
}

async function normalList(page: Page, project: string, groups: string) {
  const filters = { state_group__in: groups };
  return get<{ total_count: number; results: Issue[] }>(
    page,
    `${project}issues/?per_page=10&sub_issue=true&${new URLSearchParams({ filters: JSON.stringify(filters) })}`
  );
}

async function expectPreview(answer: Locator, list: Awaited<ReturnType<typeof normalList>>) {
  await expect(answer.locator("[data-find-count]")).toHaveAttribute("data-find-count", String(list.total_count));
  const rows = answer.locator("[data-find-row]");
  await expect(rows).toHaveCount(list.results.length);
  expect(
    new Set(await rows.evaluateAll((elements) => elements.map((row) => row.getAttribute("data-find-row"))))
  ).toEqual(new Set(list.results.map((row) => row.id)));
}

test("confirm separate sticky lines and turn a Find answer into a private project view", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const stickyPath = workspace + "stickies/";
  const before = (await get<{ results: Task[] }>(page, tasks)).results;
  const existing = new Set(before.map((task) => task.id));
  const [original] = (await get<{ results: Sticky[] }>(page, stickyPath)).results;
  expect(original.description_html).toContain('data-checked="true"');
  expect(original.description_html).toContain('data-checked="false"');

  const panel = await openAssistant(page);
  await ask(panel, copy("assistant.example.stickies"));
  await button(panel, "assistant.review").press("Enter");
  const plan = page.getByRole("dialog").filter({ has: page.getByRole("list", { name: copy("assistant.plan") }) });
  const proposals = plan.getByRole("list", { name: copy("assistant.plan"), exact: true });
  const rows = proposals.getByRole("listitem");
  await expect(rows).toHaveCount(titles.length);
  await Promise.all(
    titles.flatMap((title, index) => [
      expect(rows.nth(index).getByText(title, { exact: true })).toBeVisible(),
      expect(rows.nth(index).getByRole("checkbox")).toBeChecked(),
    ])
  );
  await expect(plan.getByText(copy("assistant.window.stickies_stay"), { exact: true })).toBeVisible();
  expect((await get<{ results: Task[] }>(page, tasks)).results).toEqual(before);
  const excluded = rows.nth(2).getByRole("checkbox");
  await excluded.press("Space");
  await expect(excluded).not.toBeChecked();
  await screen(page, "assistant-sticky-confirm");

  try {
    const [confirmed] = await Promise.all([
      page.waitForResponse(
        (response) =>
          response.request().method() === "POST" && new URL(response.url()).pathname === "/api/pz/assistant/run/"
      ),
      plan.getByRole("button", { name: arabic ? "تأكيد إجراءين" : "Confirm 2 actions", exact: true }).press("Enter"),
    ]);
    expect(confirmed.ok()).toBe(true);
    const { results } = (await confirmed.json()) as { results: { n: number; state: string }[] };
    expect(results.map(({ n, state }) => ({ n, state }))).toEqual([
      { n: 1, state: "done" },
      { n: 2, state: "done" },
    ]);
    await expect(plan.getByText(copy("assistant.window.stickies_there"), { exact: true })).toBeVisible();
    await expect(plan.getByRole("link", { name: copy("assistant.window.open_stickies"), exact: true })).toBeVisible();

    const created = (await get<{ results: Task[] }>(page, tasks)).results.filter(({ id }) => !existing.has(id));
    expect(created).toHaveLength(2);
    for (const title of titles.slice(0, 2)) {
      expect(created.find((task) => task.title === title)).toMatchObject({ title, notes: title, done_at: null });
    }
    const [remaining] = (await get<{ results: Sticky[] }>(page, stickyPath)).results;
    expect(remaining).toEqual(original);
  } finally {
    const created = (await get<{ results: Task[] }>(page, tasks)).results.filter(({ id }) => !existing.has(id));
    await Promise.all(created.map((task) => remove(page, tasks + task.id + "/")));
  }

  const projects = await get<{ identifier: string; id: string }[]>(page, workspace + "projects/");
  const orchard = projects.find(({ identifier }) => identifier === "ORC");
  expect(orchard).toBeDefined();
  const address = `${space}/projects/${orchard!.id}/`;
  const project = `${workspace}projects/${orchard!.id}/`;
  await page.goto(address + "issues/");
  const finder = await openAssistant(page);
  await ask(finder, arabic ? "عرض عناصر العمل" : "Show work items");
  const answer = finder.locator("[data-find-answer]");
  const unstarted = await normalList(page, project, "unstarted");
  expect(unstarted.total_count).toBeGreaterThan(0);
  await expectPreview(answer, unstarted);

  await button(answer, "assistant.find.edit").press("Enter");
  const value = copy("filters.row.value").replace("{index}", "1");
  const picker = answer.getByRole("button", { name: value }).or(answer.getByRole("combobox", { name: value }));
  await picker.click();
  const startedOption = page.getByRole("option", { name: copy("filters.state_group.started"), exact: true });
  await startedOption.click();
  const unstartedOption = page.getByRole("option", { name: copy("filters.state_group.unstarted"), exact: true });
  if (!(await unstartedOption.isVisible())) await picker.click();
  await unstartedOption.click();
  if (await unstartedOption.isVisible()) await picker.click();
  await button(answer, "assistant.window.done_editing").press("Enter");
  const started = await normalList(page, project, "started");
  expect(started.total_count).toBeGreaterThan(0);
  expect(started.total_count).toBeLessThan(unstarted.total_count);
  await expectPreview(answer, started);
  await screen(page, "assistant-find-edited");

  await answer.getByRole("link", { name: copy("assistant.find.open"), exact: true }).press("Enter");
  await expect(page).toHaveURL(
    (url) => url.pathname.replace(/\/$/, "") === address + "issues" && url.searchParams.has("pz_filter")
  );
  const applied = JSON.parse(new URL(page.url()).searchParams.get("pz_filter")!) as object;
  const main = page.getByRole("main");
  await Promise.all([
    ...started.results.map(({ name }) => expect(main.getByText(name, { exact: true }).first()).toBeVisible()),
    ...unstarted.results.map(({ name }) => expect(main.getByText(name, { exact: true })).toHaveCount(0)),
  ]);

  // The phone drawer dismisses after following the result. Wait for its exit animation.
  if (testInfo.project.use.isMobile) await expect(finder).toBeHidden();
  const onList = await openAssistant(page);
  await button(onList, "assistant.find.save").press("Enter");
  const create = page.getByRole("dialog").filter({ has: page.locator('input[name="name"]') });
  await create.locator('input[name="name"]').fill("Find " + randomUUID().slice(0, 8));
  let view: string | undefined;
  try {
    const [published] = await Promise.all([
      page.waitForResponse(
        (response) => response.request().method() === "POST" && new URL(response.url()).pathname === project + "views/"
      ),
      create.locator('button[type="submit"]').press("Enter"),
    ]);
    expect(published.status()).toBe(201);
    const saved = (await published.json()) as { id: string; rich_filters: object; pz: { sharing: string } };
    view = project + `views/${saved.id}/`;
    expect(saved.pz.sharing).toBe("private");
    expect(saved.rich_filters).toEqual(applied);
    await expect(page).toHaveURL((url) => url.pathname.replace(/\/$/, "") === address + `views/${saved.id}`);
  } finally {
    if (view) await remove(page, view);
  }
});

test("even admins see manual guidance instead of a department or personal task proposal", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const prompt = arabic
    ? "هل يمكنك إنشاء قسم جديد اسمه أفضل قسم؟"
    : "can you create a new department called The Best Dep";
  const check = async (role: "admin" | "manager") => {
    const person = await visit(role);
    const panel = await openAssistant(person);
    const log = conversation(panel);
    const writes: string[] = [];
    person.on("request", (request) => {
      const path = new URL(request.url()).pathname;
      if (request.method() === "POST" && ["/api/pz/assistant/run/", "/api/pz/departments/", tasks].includes(path))
        writes.push(path);
    });
    await ask(panel, arabic ? "ماذا يمكنك أن تفعل؟" : "What can you do?");
    await expect(log.getByText(copy("assistant.clarify.capabilities"), { exact: true })).toBeVisible();
    await expect(button(panel, "assistant.example.task")).toBeVisible();
    await ask(panel, prompt);
    await expect(log.getByText(copy("assistant.clarify.administration"), { exact: true })).toBeVisible();
    await expect(button(panel, "assistant.review")).toHaveCount(0);
    await expect(log.getByRole("list", { name: copy("assistant.plan"), exact: true })).toHaveCount(0);
    expect(writes).toHaveLength(0);
  };
  await check("manager");
  await check("admin");
});
