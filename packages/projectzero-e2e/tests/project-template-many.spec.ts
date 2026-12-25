// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

type Run = {
  id: string;
  done: number;
  instances: { state: string; root: { id: string; ref: string; name: string } }[];
};

test("project templates validate each row, make three projects and take them back", async ({ visit }, info) => {
  test.skip(info.project.name === "chromium-phone");
  test.setTimeout(210_000);
  const page = await visit("department");
  const ar = language() === "ar";
  const templates = "/api/pz/templates/";
  const projects = `/api/workspaces${space}/projects/`;
  const csrf = await page.request.get("/auth/get-csrf-token/");
  expect(csrf.ok()).toBe(true);
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const department = await page.request.get("/api/pz/departments/");
  expect(department.ok()).toBe(true);
  const { results } = (await department.json()) as { results: { id: string; code: string; name: { label: string } }[] };
  const ops = results.find(({ code }) => code === "OPS")!;
  const suffix = randomUUID().slice(0, 6).toUpperCase();
  const title = (ar ? "دفعة المشاريع " : "Project batch ") + suffix;
  const created = await page.request.post(templates, {
    headers,
    data: { kind: "project", name: { en: title, ar: title } },
  });
  expect(created.status(), await created.text()).toBe(201);
  const fixture = (await created.json()) as { id: string; draft_rev: number; draft: { project?: object } };
  const path = templates + fixture.id + "/";
  const lead = `viewer-${language()}@e2e.example.com`;
  const editor = `member-${language()}@e2e.example.com`;
  let runPath: string | undefined;
  let undone = false;
  try {
    const saved = await page.request.patch(path, {
      headers,
      data: {
        draft_rev: fixture.draft_rev,
        draft: {
          ...fixture.draft,
          project: { ...fixture.draft.project, kind: "project", name: title },
          variables: [{ key: "editor", type: "person", name: { en: "Editor", ar: "المحرّر" }, required: true }],
          items: [{ n: 1, title: ar ? "استعراض المشروع" : "Review the project", assignees: [{ var: "editor" }] }],
        },
      },
    });
    expect(saved.ok(), await saved.text()).toBe(true);
    const published = await page.request.post(path + "publish/", { headers });
    expect(published.status(), await published.text()).toBe(201);

    await page.goto(`${space}/templates/${fixture.id}/many`);
    const grid = page.getByRole("grid", { name: copy("templates.many.action") });
    if (size(page) === "phone") {
      await expect(page.getByText(copy("templates.many.wider"))).toBeVisible();
      await expect(grid).toHaveCount(0);
      return;
    }
    await expect(grid.getByRole("columnheader")).toHaveText([
      copy("templates.many.row"),
      copy("templates.many.project_name"),
      copy("templates.many.project_code") + " *",
      copy("templates.many.lead"),
      (ar ? "المحرّر" : "Editor") + " *",
      copy("templates.many.creates"),
    ]);
    const place = page.getByRole("combobox", { name: copy("templates.use.place"), exact: true });
    await place.click();
    await page.getByRole("option", { name: ops.name.label, exact: true }).click();
    const cell = (row: number, column: number) => grid.locator(`[data-cell="${row}-${column}"]`);
    const names = [1, 2, 3].map((number) => `${title} ${number}`);
    const codes = names.map((_, index) => `NEW${index + 1}${suffix}`);
    const sheet = names
      .map((name, index) => [name, index === 0 ? "ORC" : codes[index], lead, editor].join("\t"))
      .join("\n");
    await cell(0, 0).evaluate((input, content) => {
      const transfer = new DataTransfer();
      transfer.setData("text/plain", content);
      input.dispatchEvent(new ClipboardEvent("paste", { clipboardData: transfer, bubbles: true, cancelable: true }));
    }, sheet);
    await expect(cell(2, 0)).toHaveValue(names[2]);
    await expect(cell(0, 1)).toHaveAttribute("aria-invalid", "true");
    await expect(cell(0, 1)).toHaveAccessibleDescription(/ORC/);
    const make = page.getByRole("button", { name: copy("templates.many.create").replace("{rows}", "3"), exact: true });
    await expect(make).toBeDisabled();
    await cell(0, 1).fill(codes[0]);
    await expect(make).toBeEnabled();
    const preview = page.getByRole("button", { name: copy("templates.many.preview").replace("{n}", "1"), exact: true });
    await preview.click();
    const plan = page.locator("aside").filter({ hasText: names[0] });
    await expect(plan.getByText(codes[0], { exact: true })).toBeVisible();
    await expect(plan.getByText(`Viewer ${language().toUpperCase()}`, { exact: true })).toBeVisible();
    const editors = plan.getByText(ar ? /سيحصل شخص واحد على دور محرّر/ : /1 person will get the Editor role/);
    await expect(editors).toContainText(`Member ${language().toUpperCase()}`);
    await expect(editors).not.toContainText(`Viewer ${language().toUpperCase()}`);
    await expect(make).toBeEnabled();
    await screen(page, "project-template-many");

    const [started] = await Promise.all([
      page.waitForResponse((response) => new URL(response.url()).pathname === path + "runs/"),
      make.click(),
    ]);
    expect(started.status(), await started.text()).toBe(202);
    expect(started.request().postDataJSON()).toMatchObject({
      cells: "text",
      target: { department: ops.id, kind: "project" },
      rows: codes.map((identifier, index) => ({
        project: { name: names[index], identifier, lead },
        values: { editor },
      })),
    });
    const { id: run } = (await started.json()) as Run;
    runPath = `/api/pz/template-runs/${run}/`;
    await expect(page).toHaveURL(new RegExp(`/templates/runs/${run}/?$`));
    const undo = button(page, "templates.run.take_back");
    await expect(undo).toBeVisible({ timeout: 65_000 });
    const completed = (await (await page.request.get(runPath)).json()) as Run;
    expect(completed.done).toBe(3);
    expect(completed.instances.map(({ root }) => root.name)).toEqual(names);
    const ids = completed.instances.map(({ root }) => root.id);
    const entries = await Promise.all(ids.map((id) => page.request.get(projects + id + "/")));
    expect(entries.map((response) => response.status())).toEqual([200, 200, 200]);

    await undo.click();
    const dialog = page.getByRole("dialog", { name: copy("templates.run.ask"), exact: true });
    const [takenBack] = await Promise.all([
      page.waitForResponse((response) => new URL(response.url()).pathname === runPath + "undo/"),
      button(dialog, "templates.run.take_back").click(),
    ]);
    expect(takenBack.ok(), await takenBack.text()).toBe(true);
    const result = (await takenBack.json()) as Run;
    expect(result.instances.map(({ state }) => state)).toEqual(["undone", "undone", "undone"]);
    await expect(page.getByText(copy("templates.run.state.undone"), { exact: true })).toHaveCount(3);
    undone = true;
    const removed = await Promise.all(ids.map((id) => page.request.get(projects + id + "/")));
    expect(removed.every((response) => [403, 404].includes(response.status()))).toBe(true);
  } finally {
    if (runPath && !undone) await page.request.post(runPath + "undo/", { headers });
    await page.request.delete(path, { headers });
  }
});
