// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { copy, expect, language, screen, space, test } from "./helpers.js";

type Named = { id: string };

async function api(page: Page) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function call<T = Named>(path: string, data?: object, method = data ? "POST" : "GET"): Promise<T> {
    const response = await page.request.fetch("/api/pz/" + path, { headers, method, data });
    expect(response.ok(), method + " " + path + " " + (await response.text())).toBe(true);
    return response.status() === 204 ? (undefined as T) : await response.json();
  };
}

async function person(page: Page): Promise<Named> {
  return (await page.request.get("/api/users/me/")).json();
}

const row = (page: Page, text: string) => page.locator("[data-request-row]").filter({ hasText: text });

test("team members take, join and leave a task and share a request", async ({ visit }, info) => {
  test.setTimeout(300_000);
  const admin = await visit("admin");
  const lead = await visit("manager");
  const other = await visit("member");
  const reader = await visit("viewer");
  const department = await visit("department");
  const access = await api(admin);
  const manage = await api(department);
  const send = await api(reader);
  const edit = await api(lead);
  const roles = await access<{ results: (Named & { key: string })[] }>("roles/?per_page=100");
  const departments = await manage<{ results: (Named & { code: string })[] }>("departments/");
  const ops = departments.results.find(({ code }) => code === "OPS")!;
  const projects = `/api/workspaces${space}/projects/`;
  const places = (await (await lead.request.get(projects)).json()) as (Named & { identifier: string })[];
  const project = places.find(({ identifier }) => identifier === "ORC")!;
  const issues = projects + project.id + "/issues/";
  const { csrf_token } = await (await lead.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(lead.url()).origin };
  const suffix = randomUUID().slice(0, 7);
  const reason = "Cedar team assignment test";
  const taskName = (language() === "ar" ? "اختبار النسخة الاحتياطية " : "Test the backup ") + suffix;
  const requestName = (language() === "ar" ? "تجهيز مكتب جديد " : "Set up a new desk ") + suffix;
  const name = { en: "Facilities " + suffix, ar: "المرافق " + suffix };
  const teams: Named[] = [];
  const grants: Named[] = [];
  const first = await person(lead);
  const second = await person(other);
  const viewer = await person(reader);
  const profile = (user: Named) => space + "/profile/" + user.id + "/";

  const give = async (key: string, place: object, kind: string, id: string) => {
    grants.push(
      await access("grants/", {
        role: roles.results.find((role) => role.key === key)!.id,
        place,
        audience: [{ kind, id }],
        reason,
      })
    );
  };
  const addTeam = async (label: { en: string; ar: string }) => {
    const team = await access("teams/", { name: label });
    teams.push(team);
    const members = `teams/${team.id}/members/`;
    await access(members, { person: first.id });
    await access(members, { person: first.id, is_lead: true }, "PATCH");
    await access(members, { person: second.id });
    return team;
  };
  let task: (Named & { sequence_id: number }) | undefined;
  let ticket: (Named & { number: string }) | undefined;
  let published = false;
  const type = await manage(`departments/${ops.id}/request-types/`, {
    name,
    icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
  });
  const base = `request-types/${type.id}/`;
  try {
    const backupTeam = { en: "Backups " + suffix, ar: "النسخ الاحتياطي " + suffix };
    const backups = await addTeam(backupTeam);
    const desks = await addTeam(name);
    await give("editor", { project: project.id }, "team", backups.id);
    const question = {
      key: "purpose",
      field_id: null,
      type: "text",
      label: { en: "Purpose", ar: "الغرض" },
      help: { en: "", ar: "" },
      required: false,
      options: [],
    };
    await manage(
      base,
      { draft: { form: { sections: [{ key: "details", title: name, questions: [question] }] }, chain: { steps: [] } } },
      "PATCH"
    );
    await give("requester", { type: type.id }, "person", viewer.id);
    await give("resolver", { type: type.id }, "team", desks.id);
    await manage(base + "publish/", { reason });
    published = true;
    const created = await lead.request.post(issues, { headers, data: { name: taskName } });
    expect(created.status(), await created.text()).toBe(201);
    task = (await created.json()) as Named & { sequence_id: number };
    const taskUrl = `${space}/browse/ORC-${task.sequence_id}/`;
    await lead.goto(taskUrl);
    await lead.getByText(copy("team-work.no_team"), { exact: true }).first().click();
    await lead.getByText(backupTeam[language()], { exact: true }).last().click();
    await expect(
      lead.getByText(copy("team-work.nobody"), { exact: true }).filter({ visible: true }).first()
    ).toBeVisible();
    await reader.goto(taskUrl);
    await expect(
      reader.getByText(backupTeam[language()], { exact: true }).filter({ visible: true }).first()
    ).toBeVisible();
    await expect(reader.getByText(copy("team-work.take"), { exact: true })).toHaveCount(0);
    await expect(reader.locator('a[href*="/my-teams"]')).toHaveCount(0);
    ticket = await send<Named & { number: string }>("requests/", { type: type.id, title: requestName });
    await send(`requests/${ticket.id}/submit/`, {});
    await manage(`requests/${ticket.id}/give-to-team/`, { team: desks.id });
    await lead.goto(profile(first));
    const block = lead.getByRole("region", { name: copy("team-work.tab"), exact: true });
    await expect(block).toContainText(taskName);
    await expect(block).toContainText(requestName);
    await block.getByRole("link", { name: new RegExp(copy("your-work.see_all")) }).click();
    await expect(lead).toHaveURL(/my-teams/);
    await other.emulateMedia({ colorScheme: "dark" });
    await other.goto(profile(second) + "my-teams/");
    await expect(row(lead, taskName)).toBeVisible();
    await expect(row(other, taskName)).toBeVisible();
    await expect(row(other, requestName)).toBeVisible();
    await screen(lead, "my-teams");
    await lead.screenshot({ path: info.outputPath("my-teams.png"), animations: "disabled" });
    await row(lead, taskName).getByRole("button").click();
    await expect(row(lead, taskName)).not.toContainText(copy("team-work.nobody"));
    const conflict = other.waitForResponse(
      (response) => response.url().endsWith("/team/take/") && response.status() === 409
    );
    await row(other, taskName).getByRole("button").click();
    await conflict;
    const toast = other.locator('[role="alertdialog"]');
    await expect(toast.getByText(copy("team-work.taken").split("{name}")[1]!.trim())).toBeVisible();
    await toast.getByText(copy("team-work.join"), { exact: true }).click();
    const taskState = () => edit<{ assignees: Named[] }>(`items/${task!.id}/team/`);
    await expect.poll(async () => (await taskState()).assignees.length).toBe(2);
    await expect(row(other, taskName).getByText(copy("team-work.join"))).toHaveCount(0);
    await row(other, taskName).getByRole("button").click();
    await other.getByRole("menuitem", { name: copy("team-work.leave") }).click();
    await expect.poll(async () => (await taskState()).assignees.length).toBe(1);
    await row(lead, requestName).getByRole("button").click();
    await expect(row(lead, requestName)).not.toContainText(copy("team-work.nobody"));
    await other.reload();
    await row(other, requestName)
      .getByRole("button", { name: copy("team-work.join") })
      .click();
    await expect(row(other, requestName).getByText(copy("team-work.join"))).toHaveCount(0);
    await screen(other, "my-teams-dark");
    await other.screenshot({ path: info.outputPath("my-teams-dark.png"), animations: "disabled" });
    await row(other, requestName).getByRole("link").click();
    const panel = other.getByRole("dialog", { name: requestName });
    await expect(panel).toBeVisible();
    const people = await Promise.all(
      [lead, other].map(
        async (page) => (await (await page.request.get("/api/users/me/")).json()).display_name as string
      )
    );
    await Promise.all(people.map((display) => expect(panel.locator("[data-request-state]")).toContainText(display)));
  } finally {
    if (task) {
      await edit(`items/${task.id}/team/`, { team: null }, "PUT");
      await lead.request.delete(issues + task.id + "/", { headers });
    }
    if (ticket) {
      const path = `requests/${ticket.id}/`;
      const current = await manage<{ assignee_ids: string[] }>(path);
      if (current.assignee_ids.length) await manage(path + "assign/", { resolver: null });
      await manage(path + "give-to-team/", { team: null });
      await send(path + "cancel/", {});
    }
    await Promise.all(grants.map((grant) => access(`grants/${grant.id}/`, {}, "DELETE")));
    await Promise.all(teams.map((team) => access(`teams/${team.id}/`, {}, "DELETE")));
    if (published) await manage(base + "retire/", {});
    else await manage(base, {}, "DELETE");
  }
});
