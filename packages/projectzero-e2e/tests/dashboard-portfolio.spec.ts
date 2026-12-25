/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { randomUUID } from "node:crypto";
import { askQuestion, button, copy, expect, language, screen, space, test } from "./helpers.js";

test("portfolio and workload compare delivery and deadlines across visible projects", async ({ visit }, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const dashboards = "/api/pz/dashboards/";
  const projects = "/api/workspaces" + space + "/projects/";
  const list = (await (await page.request.get(projects)).json()) as { id: string; identifier: string; name: string }[];
  const project = list.find((row) => row.identifier === "ORC")!;
  const tasks = projects + project.id + "/issues/";
  const title = (ar ? "تسليم المشروع " : "Project delivery ") + randomUUID().slice(0, 7);
  const { id: viewer } = await (await page.request.get("/api/users/me/")).json();
  const report = await page.request.post(dashboards, { headers, data: { name: { en: title, ar: title } } });
  expect(report.status(), await report.text()).toBe(201);
  const { id } = await report.json();
  const path = dashboards + id + "/";
  let issue: string | undefined;
  try {
    const item = await page.request.post(tasks, {
      headers,
      data: { name: title, assignee_ids: [viewer], target_date: "2021-03-10" },
    });
    expect(item.status(), await item.text()).toBe(201);
    issue = (await item.json()).id;
    const stored = await page.request.get(tasks + issue + "/");
    expect(stored.ok()).toBe(true);
    expect(await stored.json()).toMatchObject({ assignee_ids: [viewer] });
    await page.goto(space + "/dashboards/" + id + "/");
    await button(page, "dashboards.page.edit").first().click();
    async function add(key: "portfolio" | "workload" | "due_week") {
      const question = copy("dashboards.presets." + key + ".question");
      const editor = await askQuestion(page, key);
      const [saved] = await Promise.all([
        page.waitForResponse((r) => r.request().method() === "POST" && new URL(r.url()).pathname === path + "cards/"),
        button(editor, "dashboards.editor.save").click(),
      ]);
      expect(saved.status(), await saved.text()).toBe(201);
      const card = await saved.json();
      expect(card.spec.source).toBe("work_items");
      await expect(editor).toBeHidden();
      const widget = page.getByRole("region", { name: question, exact: true });
      await expect(widget).toBeVisible();
      const base = path + "cards/" + card.id + "/";
      const data = await (await page.request.post(base + "data/", { headers, data: {} })).json();
      expect(data.error).toBeNull();
      expect(data.total.count).toBeGreaterThan(0);
      const csv = await page.request.get(base + "data.csv");
      expect(csv.status()).toBe(200);
      return { card, data, csv: await csv.text(), widget };
    }
    const portfolio = await add("portfolio");
    expect(portfolio.card.spec.group_by.key).toBe("project_id");
    expect(portfolio.csv).toContain(project.name);
    await expect(portfolio.widget).toContainText(project.name);
    const load = await add("workload");
    expect(load.card.spec.group_by.key).toBe("assignees__id");
    expect(Number(load.data.total.values[1])).toBeGreaterThanOrEqual(1);
    expect(load.data.groups).toContainEqual(expect.objectContaining({ key: viewer }));
    const week = await add("due_week");
    expect(week.card.spec.group_by).toMatchObject({ key: "target_date", bucket: "week" });
    await screen(page, "portfolio");
    await page.screenshot({ path: info.outputPath("portfolio.png"), animations: "disabled" });
  } finally {
    await page.request.delete(path, { headers });
    if (issue) await page.request.delete(tasks + issue + "/", { headers });
  }
});
