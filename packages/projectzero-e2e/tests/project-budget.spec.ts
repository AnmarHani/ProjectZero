// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

test("a manager records costs in General settings and a maintainer cannot see the budget", async ({ visit }, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(200_000);
  const manager = await visit("department");
  const maintainer = await visit("member");
  const suffix = randomUUID().slice(0, 6);
  const name = (ar ? "مشروع التكلفة " : "Project costs ") + suffix;
  const note = (ar ? "تذكرة القطار " : "Train ticket ") + suffix;
  const projects = `/api/workspaces${space}/projects/`;
  const { csrf_token } = await (await manager.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(manager.url()).origin };
  const { id: person, display_name } = (await (await maintainer.request.get("/api/users/me/")).json()) as {
    id: string;
    display_name: string;
  };
  const { results } = (await (await manager.request.get("/api/pz/departments/")).json()) as {
    results: { id: string; code: string }[];
  };
  const post = async (path: string, data: object) => {
    const response = await manager.request.post(path, { headers, data });
    expect(response.ok(), path + " " + (await response.text())).toBe(true);
    return (await response.json()) as { id: string };
  };
  const { id: project } = await post(projects, {
    name,
    identifier: "BC" + suffix.toUpperCase(),
    department: results.find((d) => d.code === "OPS")!.id,
  });
  const settings = `${space}/settings/projects/${project}/`;
  const path = `/api/pz/projects/${project}/budget/`;
  const section = { name: copy("budget.title"), exact: true };
  const budget = manager.getByRole("region", section);
  const dialog = manager.getByRole("dialog");
  const amount = dialog.getByRole("textbox", { name: copy("budget.amount") });
  const save = async (part: string, method: "PUT" | "POST") => {
    const [response] = await Promise.all([
      manager.waitForResponse((r) => new URL(r.url()).pathname === path + part && r.request().method() === method),
      button(dialog, "budget.save").click(),
    ]);
    expect(response.ok(), await response.text()).toBe(true);
    await expect(dialog).toBeHidden();
    return response.json();
  };
  try {
    const place = { project };
    const { roles } = (await (
      await manager.request.get("/api/pz/grants/", { params: { place: JSON.stringify(place) } })
    ).json()) as { roles: { id: string; key: string }[] };
    await post("/api/pz/grants/", {
      place,
      role: roles.find((r) => r.key === "maintainer")!.id,
      audience: [{ kind: "person", id: person }],
    });
    await manager.goto(settings);
    await button(budget, "budget.set").click();
    await amount.fill(ar ? "١٢٠" : "120");
    await screen(manager, "project-budget-set");
    const initial = await save("", "PUT");
    expect(initial.can_manage).toBe(true);
    expect(Number(initial.amount)).toBe(120);
    await budget.getByText(copy("budget.details"), { exact: true }).click();
    await button(budget, "budget.add_expense").click();
    await amount.fill("0");
    await button(dialog, "budget.save").click();
    await expect(dialog.getByRole("alert")).toHaveText(copy("budget.positive"));
    await amount.fill(ar ? "١٤٥" : "145");
    await dialog.getByRole("textbox", { name: copy("budget.note") }).fill(note);
    const receipt = await save("expenses/", "POST");
    expect(Number(receipt.remaining)).toBe(-25);
    await expect(budget).toContainText(copy("budget.over"));
    await expect(budget).toContainText(note);
    await budget.getByRole("button", { name: copy("budget.edit_expense") }).click();
    await amount.fill("35");
    const changed = await save("expenses/" + receipt.expenses[0].id + "/", "PUT");
    expect(Number(changed.remaining)).toBe(85);
    await expect(budget).toContainText(copy("budget.remaining"));
    await button(budget, "budget.add_rate").click();
    await dialog.getByLabel(copy("budget.person")).click();
    await manager.getByRole("option").filter({ hasText: display_name }).click();
    await dialog.getByRole("textbox", { name: copy("budget.hourly") }).fill("50");
    await screen(manager, "project-budget-rate");
    const priced = await save("rates/", "POST");
    expect(priced.rates[0]).toMatchObject({ user_id: person, starts_on: initial.today });
    await expect(budget).toContainText(display_name);
    await expect(budget.getByRole("button", { name: copy("budget.edit_rate") })).toHaveCount(0);
    await button(budget, "budget.edit").click();
    await expect(dialog).toContainText(copy("budget.currency_locked"));
    await expect(dialog.getByRole("combobox")).toHaveCount(0);
    await manager.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await budget.scrollIntoViewIfNeeded();
    await screen(manager, "project-budget-costs");
    await manager.screenshot({ path: info.outputPath("project-budget.png"), animations: "disabled" });
    expect((await maintainer.request.get(path)).status()).toBe(404);
    const reads: string[] = [];
    maintainer.on("request", (r) => {
      if (new URL(r.url()).pathname === path) reads.push(r.method());
    });
    const [me] = await Promise.all([
      maintainer.waitForResponse((r) => new URL(r.url()).pathname === "/api/pz/me/"),
      maintainer.goto(settings),
    ]);
    expect((await me.json()).permissions.projects[project]).toContain("project.manage");
    await expect(maintainer.locator('input[name="name"]')).toHaveValue(name);
    await expect(maintainer.getByRole("region", section)).toHaveCount(0);
    await expect(maintainer.getByText(note)).toHaveCount(0);
    expect(reads).toEqual([]);
  } finally {
    const removed = await manager.request.delete(projects + project + "/", { headers });
    expect(removed.ok(), await removed.text()).toBe(true);
  }
});
