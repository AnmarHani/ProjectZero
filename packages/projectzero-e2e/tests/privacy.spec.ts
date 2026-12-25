// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { button, copy, expect, language, planeCopy, screen, space, test } from "./helpers.js";

test("counts, emergency access and a manager's notice respect project boundaries", async ({ visit }, info) => {
  // An emergency grant lasts a day. Use a new private item for each run, including a retry on the same stack.
  const manager = await visit("manager");
  const run = Date.now().toString(36);
  const title = "Stock check " + run;
  const root = "/api/workspaces/cedar/projects/";
  const available = await manager.request.get(root);
  expect(available.ok()).toBe(true);
  const orchard = ((await available.json()) as { name: string; id: string }[]).find((p) => p.name === "Orchard");
  expect(orchard).toBeDefined();
  const { csrf_token } = (await (await manager.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const created = await manager.request.post(root + orchard!.id + "/issues/", {
    headers: { "X-CSRFToken": csrf_token, Origin: new URL(manager.url()).origin },
    data: { name: title },
  });
  expect(created.status()).toBe(201);
  const { sequence_id } = (await created.json()) as { sequence_id: number };
  const number = "ORC-" + sequence_id;
  const reason = `Need to confirm the inventory total for ${number} (${run})`;

  const admin = await visit("admin");
  const projects = await admin.request.get(root);
  expect(projects.ok()).toBe(true);
  expect(await projects.json()).toEqual([]);
  const noProjects = planeCopy("workspace", "workspace_projects.empty_state.general.title");
  await admin.goto(space + "/projects/");
  await expect(admin).toHaveTitle(new RegExp(copy("shell.navigation.all_projects")));
  await expect(admin.getByRole("heading", { name: noProjects, exact: true })).toBeVisible();
  await expect(admin.getByText(/Orchard|Nursery/)).toHaveCount(0);
  await screen(admin, "admin-projects");

  await admin.goto(space + "/analytics/overview/");
  const taskCount = (name: string) => admin.getByRole("row").filter({ hasText: name }).getByRole("cell").last();
  await expect(taskCount("Orchard")).toBeVisible();
  expect(Number(await taskCount("Orchard").innerText())).toBeGreaterThanOrEqual(5);
  await expect(taskCount("Nursery")).toHaveText("0");
  await expect(admin.getByText(/Seed inventory/)).toHaveCount(0);
  await expect(admin.getByText(title)).toHaveCount(0);
  await screen(admin, "analytics");
  await admin.goto(space + "/settings/emergency-access/");
  const field = admin.getByPlaceholder("WEB-17");
  await field.fill(number);
  await field.press("Enter");
  const confirm = admin.getByRole("dialog");
  await expect(button(confirm, "emergency.dialog.open")).toBeDisabled();
  await confirm.getByRole("textbox").fill(reason);
  await screen(admin, "emergency-reason");
  await button(confirm, "emergency.dialog.open").click();
  await expect(admin.getByText(title, { exact: true })).toBeVisible();
  const emergencyUntil = copy("emergency.banner.until").split("{time}")[0].trim();
  await expect(admin.getByText(emergencyUntil, { exact: false })).toBeInViewport({ ratio: 1 });
  await expect(admin.getByText(reason, { exact: false })).toBeInViewport({ ratio: 1 });
  await expect(admin.locator('[contenteditable="true"]')).toHaveCount(0);
  await screen(admin, "emergency-read-only");
  await admin.screenshot({ path: info.outputPath("emergency-read-only.png"), animations: "disabled" });

  await manager.goto(space + "/notifications/");
  await expect(manager.getByText(reason, { exact: false })).toBeVisible();
  await screen(manager, "manager-inbox");

  // Once this admin has ended their temporary access, the audit log must redact the item again.
  const adminCsrf = (await (await admin.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const ended = await admin.request.delete(`/api/pz/items/${number}/emergency-access/`, {
    headers: { "X-CSRFToken": adminCsrf.csrf_token, Origin: new URL(admin.url()).origin },
  });
  expect(ended.status()).toBe(204);
  await admin.goto(space + "/settings/audit-log/");
  const audit = admin.getByRole("table");
  const redaction = copy("audit.hidden");
  const row = audit.getByRole("row").filter({ hasText: number }).filter({ hasText: redaction }).first();
  const hidden = row.getByText(redaction, { exact: true }).filter({ visible: true });
  await expect(hidden).toBeInViewport({ ratio: 1 });
  await expect(row).not.toContainText(reason);
  const box = await hidden.boundingBox();
  if (!box) throw new Error("The audit redaction notice must be visible");
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(admin.viewportSize()!.width);
  await screen(admin, "redacted-audit-row");
  await admin.screenshot({ path: info.outputPath("redacted-audit-row.png"), animations: "disabled" });

  const viewer = await visit("viewer");
  await viewer.goto(space + "/browse/" + number + "/");
  await expect(viewer.getByText(title, { exact: true }).first()).toBeVisible();
  // The Reader may comment, while the title and description stay read-only.
  await expect(viewer.locator("#title-input")).toHaveCount(0);
  const comment = viewer.locator('[contenteditable="true"]:visible');
  await expect(comment).toHaveCount(1);
  const text = "Inventory checked " + number + " " + run;
  await comment.fill(text);
  const submit = viewer.getByRole("button", { name: language() === "ar" ? "تعليق" : "Comment", exact: true });
  await expect(submit).toBeEnabled();
  const posted = viewer.waitForResponse((r) => r.request().method() === "POST" && r.url().endsWith("/comments/"));
  await submit.click();
  expect((await posted).status()).toBe(201);
  await expect(viewer.getByText(text, { exact: true })).toBeVisible();
  await screen(viewer, "viewer-item");

  const member = await visit("member");
  await member.goto(space + "/settings/sign-in/");
  await expect(member.getByText(copy("shell.no_access"))).toBeVisible();
  await expect(member.getByText(copy("signin.google.client_id"))).toHaveCount(0);
  await screen(member, "settings-denied");
});
