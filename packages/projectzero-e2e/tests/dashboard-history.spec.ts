// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { askQuestion, button, copy, expect, language, screen, space, test, widgetSource } from "./helpers.js";

test("cycle and status history widgets show recorded coverage in the editor and report", async ({ visit }, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const dashboards = "/api/pz/dashboards/";
  const projects = `/api/workspaces${space}/projects/`;
  const list = (await (await page.request.get(projects)).json()) as { id: string; identifier: string }[];
  const project = projects + list.find((row) => row.identifier === "ORC")!.id + "/";
  const title = (ar ? "سجل الدورة " : "Cycle history ") + randomUUID().slice(0, 6);
  const cleanup: string[] = [];
  async function create(path: string, data: object) {
    const response = await page.request.post(path, { headers, data });
    expect(response.status(), await response.text()).toBe(201);
    const { id } = (await response.json()) as { id: string };
    cleanup.unshift(path + id + "/");
    return id;
  }
  try {
    const issue = await create(project + "issues/", { name: title });
    const cycle = await create(project + "cycles/", { name: title });
    const membership = await page.request.post(project + "cycles/" + cycle + "/cycle-issues/", {
      headers,
      data: { issues: [issue] },
    });
    expect(membership.ok(), await membership.text()).toBe(true);
    const report = await create(dashboards, { name: { en: title, ar: title } });
    await page.goto(`${space}/dashboards/${report}/`);
    await button(page, "dashboards.page.edit").first().click();
    async function add(source: "cycle_history" | "status_history") {
      const question = copy(`dashboards.presets.${source}.question`);
      const editor = await askQuestion(page, source);
      await expect(widgetSource(editor, source)).toBeVisible();
      await expect(editor.getByText(copy(`dashboards.editor.${source}_hint`), { exact: true })).toBeVisible();
      const [saved] = await Promise.all([
        page.waitForResponse(
          (r) => r.request().method() === "POST" && new URL(r.url()).pathname === dashboards + report + "/cards/"
        ),
        button(editor, "dashboards.editor.save").click(),
      ]);
      expect(saved.status(), await saved.text()).toBe(201);
      const card = await saved.json();
      expect(card.spec.source).toBe(source);
      await expect(editor).toBeHidden();
      const path = dashboards + report + "/cards/" + card.id + "/";
      const data = await (await page.request.post(path + "data/", { headers, data: {} })).json();
      expect(data.error).toBeNull();
      expect(data.total.count).toBeGreaterThan(0);
      expect(data.history.first_day).toMatch(/^\d{4}-\d{2}-\d{2}$/);
      const widget = page.getByRole("region", { name: question, exact: true });
      await expect(widget.getByText(data.history.note, { exact: true })).toBeVisible();
      const csv = await page.request.get(path + "data.csv");
      expect(csv.ok()).toBe(true);
      expect(await csv.text()).toContain(data.history.first_day);
      return card.spec;
    }
    expect(await add("cycle_history")).toMatchObject({
      group_by: { key: "snapshot_day", bucket: "day" },
      measures: [{ fn: "count" }, { fn: "sum", key: "completed_days" }],
    });
    expect(await add("status_history")).toMatchObject({
      group_by: { key: "state_id" },
      measures: [{ fn: "sum", key: "status_hours" }],
    });
    await screen(page, "dashboard-history");
    await page.screenshot({ path: info.outputPath("dashboard-history.png"), animations: "disabled" });
  } finally {
    for (const path of cleanup) {
      // eslint-disable-next-line no-await-in-loop -- remove the test report and cycle before the item
      await page.request.delete(path, { headers });
    }
  }
});
