// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, openAssistant, screen, space, test } from "./helpers.js";

type Draft = { id: string; draft_rev: number; draft: object };
const templates = "/api/pz/templates/";

async function ask(page: Page, text: string) {
  const panel = await openAssistant(page);
  await panel.getByRole("textbox", { name: copy("assistant.field"), exact: true }).fill(text);
  await button(panel, "assistant.send").press("Enter");
  return panel;
}

test("assistant drafts are private and work from templates requires a reviewed destination and values", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const projects = (await (await page.request.get(`/api/workspaces${space}/projects/`)).json()) as {
    id: string;
    identifier: string;
  }[];
  const project = projects.find(({ identifier }) => identifier === "ORC")!;
  const address = `${space}/projects/${project.id}/issues/`;
  await page.goto(address);
  const writes: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.startsWith(templates) && request.method() !== "GET" && !path.endsWith("/preview/")) writes.push(path);
  });

  const initial = arabic ? "تسليم" : "Handoff";
  const name = initial + " " + randomUUID().slice(0, 6);
  const panel = await ask(page, arabic ? "أنشئ قالبًا باسم تسليم" : "Create a template named Handoff");
  const draft = panel.locator('[data-template-answer="new"]');
  await button(draft, "templates.new.title").press("Enter");
  const editor = page.getByRole("dialog", { name: copy("templates.new.title") });
  const field = editor.getByRole("textbox", { name: copy(arabic ? "common.name.ar" : "common.name.en") });
  await expect(field).toHaveValue(initial);
  await field.fill(name);
  await expect(editor.getByRole("combobox")).toHaveCount(0);
  expect(writes).toEqual([]);
  const [response] = await Promise.all([
    page.waitForResponse((res) => new URL(res.url()).pathname === templates && res.request().method() === "POST"),
    button(editor, "templates.new.submit").press("Enter"),
  ]);
  expect(response.status()).toBe(201);
  const saved = (await response.json()) as Draft;
  const path = templates + saved.id + "/";
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  try {
    expect(saved).toMatchObject({
      kind: "work_item",
      name: { label: name },
      version: null,
      sharing: { state: "private" },
    });
    await expect(page).toHaveURL((url) => url.pathname.replace(/\/$/, "").endsWith("/templates/" + saved.id));
    expect(writes).toEqual([templates]);
    // Supply a published fixture through the standard API, independently of the assistant.
    await page.goto(address);
    const prepared = await page.request.patch(path, {
      headers,
      data: {
        draft_rev: saved.draft_rev,
        draft: {
          ...saved.draft,
          variables: [{ key: "task", type: "text", name: { en: "Task", ar: "المهمة" }, required: true }],
          items: [{ n: 1, title: "{{task}}" }],
        },
      },
    });
    expect(prepared.status()).toBe(200);
    expect((await page.request.post(path + "publish/", { headers })).status()).toBe(201);

    const title = arabic ? "مراجعة" : "Review";
    const reopened = await ask(
      page,
      arabic ? `أنشئ مهمة باسم ${title} من قالب ${name}` : `Create a task named ${title} from template ${name}`
    );
    const use = reopened.locator('[data-template-answer="use"]');
    const [preview] = await Promise.all([
      page.waitForResponse((res) => new URL(res.url()).pathname === path + "preview/"),
      use.getByRole("button", { name }).press("Enter"),
    ]);
    expect(preview.status()).toBe(200);
    expect(preview.request().postDataJSON()).toMatchObject({
      version: 1,
      target: { project: project.id },
      rows: [{ values: { task: title } }],
    });
    const review = page.getByRole("dialog", { name: copy("templates.use.title").replace("{name}", name) });
    await expect(review.getByText(title, { exact: true })).toBeVisible();
    await screen(page, "assistant-template-review");
    await page.keyboard.press("Escape");
    await expect(review).toBeHidden();
    await expect(reopened).toBeVisible();
    expect(writes).toEqual([templates]);
  } finally {
    expect((await page.request.delete(path, { headers })).status()).toBe(204);
  }
});
