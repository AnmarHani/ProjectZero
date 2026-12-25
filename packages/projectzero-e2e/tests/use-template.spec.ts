// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { copy, expect, language, newWorkItem, screen, size, space, test } from "./helpers.js";

test("preview a shared work item template, return to the draft and create it once", async ({ visit }, info) => {
  test.setTimeout(200_000);
  const page = await visit("manager");
  const ar = language() === "ar";
  const projects = "/api/workspaces" + space + "/projects/";
  const list = (await (await page.request.get(projects)).json()) as { id: string; identifier: string }[];
  const project = list.find((row) => row.identifier === "ORC")!;
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const serial = randomUUID().slice(0, 7);
  const name = (ar ? "تجهيز فرع " : "Open an office ") + serial;
  const saved = await page.request.post("/api/pz/templates/", {
    headers,
    data: { kind: "work_item", name: { en: name, ar: name } },
  });
  expect(saved.status(), await saved.text()).toBe(201);
  const draft = await saved.json();
  const path = "/api/pz/templates/" + draft.id + "/";
  const topic = ar ? "الفرع" : "Office";
  const branch = (ar ? "الشرقية " : "East ") + serial;
  const buddy = ar ? "المرافق" : "Buddy";
  const typed = (ar ? "مسودة " : "My draft ") + serial;
  const label = ar ? "إنشاء الوسم الناقص" : "Create the missing label";
  let run: string | undefined;
  try {
    const prepared = await page.request.patch(path, {
      headers,
      data: {
        draft_rev: draft.draft_rev,
        draft: {
          ...draft.draft,
          variables: [
            { key: "branch", type: "text", name: { en: "Office", ar: "الفرع" }, required: true },
            { key: "buddy", type: "person", name: { en: "Buddy", ar: "المرافق" } },
          ],
          items: [
            {
              n: 1,
              title: "{{branch}}",
              start: "START",
              due: "START + 2",
              labels: [{ name }],
              assignees: [{ var: "buddy" }],
            },
          ],
        },
      },
    });
    expect(prepared.status(), await prepared.text()).toBe(200);
    const published = await page.request.post(path + "publish/", { headers });
    expect(published.status(), await published.text()).toBe(201);
    const shared = await page.request.put(path + "sharing/", {
      headers,
      data: { audience: [], places: [{ kind: "project", id: project.id }] },
    });
    expect(shared.status(), await shared.text()).toBe(200);

    const open = async (actor: Page) => {
      await actor.goto(space + "/projects/" + project.id + "/issues/");
      await expect(actor.locator('a[href*="/browse/ORC-"]').first()).toBeVisible();
      await newWorkItem(actor).click();
    };
    const choose = async (actor: Page) => {
      await actor.getByRole("combobox", { name: copy("templates.from.choose"), exact: true }).click();
      await actor.getByPlaceholder(copy("templates.search")).last().fill(serial);
      const option = actor.getByRole("option").filter({ hasText: name });
      await expect(option).toBeVisible();
      if (size(actor) === "desktop") {
        await option.hover();
        await expect(actor.locator("aside").filter({ hasText: buddy })).toContainText(topic);
      }
      await option.click();
      await expect(
        actor.getByRole("combobox", { name: copy("templates.from.chosen").replace("{name}", name), exact: true })
      ).toBeVisible();
      await expect(actor.locator("#pz-field-branch")).toBeVisible();
    };
    const missing = (actor: Page) => actor.getByRole("checkbox", { name: label });
    const member = await visit("member");
    await open(member);
    await choose(member);
    await member.locator("#pz-field-branch").fill(branch);
    await expect(member.getByText(copy("templates.use.left_out"), { exact: true })).toBeVisible();
    await expect(missing(member)).toHaveCount(0);

    await page.goto(space + "/templates/" + draft.id + "/");
    await page.getByRole("button", { name: copy("templates.use.action"), exact: true }).click();
    await expect(page.locator("#pz-field-branch")).toBeVisible();
    await page.getByRole("button", { name: copy("templates.from.remove").replace("{name}", name) }).click();
    await expect(page.locator('input[name="name"]')).toBeVisible();

    await open(page);
    const input = page.getByRole("dialog").getByPlaceholder(ar ? "العنوان" : "Title", { exact: true });
    await input.fill(typed);
    await choose(page);
    await page.getByRole("button", { name: copy("templates.from.remove").replace("{name}", name) }).click();
    await expect(input).toHaveValue(typed);
    await choose(page);
    const dialog = page.getByRole("dialog").filter({ has: page.locator("#pz-field-branch") });
    const submit = dialog.locator('button[type="submit"]:visible').last();
    await expect(submit).toBeDisabled();
    const preview = page.waitForResponse(
      (response) =>
        response.url().endsWith(path + "preview/") && response.request().postDataJSON().rows[0].values.branch === branch
    );
    await page.locator("#pz-field-branch").fill(branch);
    const plan = (await (await preview).json()).plan;
    expect(plan.ok).toBe(true);
    expect(plan.items[0].title).toBe(branch);
    const region = dialog.getByRole("region", { name: copy("templates.use.plan") });
    const toggle = region.getByRole("button", { name: copy("templates.use.plan") });
    if (size(page) === "phone") await expect(toggle).toHaveAttribute("aria-expanded", "false");
    if (await toggle.isVisible()) await toggle.click();
    await expect(region).toContainText(branch);
    await expect(region).toContainText(buddy);
    await missing(page).click();
    await expect(submit).toBeDisabled();
    await expect(region).toContainText(name);
    await expect(missing(page)).toBeChecked();
    await missing(page).click();
    await expect(submit).toBeEnabled();
    await screen(page, "template-preview");
    await page.screenshot({ path: info.outputPath("template-preview.png"), animations: "disabled" });
    const requests: string[] = [];
    page.on("request", (request) => {
      if (request.url().endsWith(path + "runs/")) requests.push(request.headers()["idempotency-key"]);
    });
    const response = page.waitForResponse((reply) => reply.url().endsWith(path + "runs/"));
    await submit.evaluate((button: HTMLButtonElement) => {
      button.click();
      button.click();
    });
    const result = await response;
    expect(result.status(), await result.text()).toBe(201);
    const made = await result.json();
    run = made.id;
    await expect(dialog).toHaveCount(0);
    expect(requests).toEqual([expect.stringMatching(/^[0-9a-f-]{36}$/i)]);
    expect(made.instances).toHaveLength(1);
    const issue = await page.request.get(projects + project.id + "/issues/" + made.instances[0].root.id + "/");
    expect(await issue.json()).toMatchObject({
      name: branch,
      start_date: plan.items[0].start,
      target_date: plan.items[0].due,
    });
  } finally {
    if (run) await page.request.post("/api/pz/template-runs/" + run + "/undo/", { headers });
    await page.request.delete(path, { headers });
  }
});
