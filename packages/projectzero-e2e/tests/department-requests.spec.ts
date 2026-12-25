// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { copy, expect, language, planeCopy, screen, space, test } from "./helpers.js";

type Named = { id: string };
type Status = Named & { standard: string; label: string };

async function api(page: Page) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function call<T = Named>(path: string, data?: object, method = data ? "POST" : "GET"): Promise<T> {
    const response = await page.request.fetch("/api/pz/" + path, { headers, method, data });
    expect(response.ok(), method + " " + path + " " + (await response.text())).toBe(true);
    return response.status() === 204 ? (undefined as T) : await response.json();
  };
}

/** The switch between list, board and calendar, as Plane has it above its work items. */
function layoutTab(page: Page, layout: "list" | "kanban" | "calendar") {
  return page
    .getByRole("tablist", { name: planeCopy("common", "common.layout"), exact: true })
    .getByRole("tab", { name: planeCopy("work-item", `issue.layouts.title.${layout}`), exact: true });
}

async function person(page: Page): Promise<Named> {
  return (await page.request.get("/api/users/me/")).json();
}

test("a department lists requests for its manager, type reader and resolver, as a list, a board and a calendar", async ({
  visit,
}, info) => {
  test.setTimeout(270_000);
  const manager = await visit("department");
  const admin = await visit("admin");
  const requester = await visit("member");
  const resolver = await visit("manager");
  const reader = await visit("viewer");
  const manage = await api(manager);
  const send = await api(requester);
  const access = await api(admin);
  const roles = await access<{ results: (Named & { key: string })[] }>("roles/?per_page=100");
  const departments = await manage<{ results: (Named & { code: string })[] }>("departments/");
  const department = departments.results.find(({ code }) => code === "OPS")!;
  const suffix = randomUUID().slice(0, 8);
  const name = { en: "Equipment " + suffix, ar: "معدات " + suffix };
  const title = (language() === "ar" ? "حاسوب للمحاسب الجديد " : "Laptop for the new accountant ") + suffix;
  const type = await manage(`departments/${department.id}/request-types/`, {
    name,
    icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
  });
  const base = `request-types/${type.id}/`;
  const reason = "Cedar department requests test";
  const grants: Named[] = [];
  const give = async (key: string, page: Page) => {
    grants.push(
      await access("grants/", {
        role: roles.results.find((role) => role.key === key)!.id,
        place: { type: type.id },
        audience: [{ kind: "person", id: (await person(page)).id }],
        reason,
      })
    );
  };
  let published = false;
  let ticket: (Named & { number: string }) | undefined;
  try {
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
    await give("requester", requester);
    await give("resolver", resolver);
    await give("reader", reader);
    await manage(base + "publish/", { reason });
    published = true;
    ticket = await send<Named & { number: string }>("requests/", { type: type.id, title });
    await send(`requests/${ticket.id}/submit/`, {});
    const route = space + "/departments/OPS/requests/";
    const url = route + "?type=" + type.id;
    const row = (page: Page) => page.locator("[data-request-row]").filter({ hasText: title });
    const chip = (page: Page, filter: string) =>
      page.locator("button[aria-pressed]").filter({ hasText: copy("department-requests.filter." + filter) });
    await manager.goto(url);
    await expect(row(manager)).toBeVisible();
    await chip(manager, "open").click();
    await expect(manager).toHaveURL(/filter=open/);
    await expect(chip(manager, "open")).toHaveAttribute("aria-pressed", "true");
    await screen(manager, "department-requests");
    await manager.screenshot({ path: info.outputPath("department-requests.png"), animations: "disabled" });
    await row(manager).getByRole("link").click();
    await expect(manager.getByRole("dialog", { name: title })).toBeVisible();
    await manager.keyboard.press("Escape");
    await expect(manager).toHaveURL(url + "&filter=open");
    await chip(manager, "resolved").click();
    await expect(manager.getByText(copy("department-requests.no_match"), { exact: true })).toBeVisible();
    await manager.emulateMedia({ colorScheme: "dark" });
    await manager.goto(url);
    await expect(row(manager)).toBeVisible();
    await expect(manager.locator("html")).toHaveAttribute("data-theme", "dark");
    await screen(manager, "department-requests-dark");
    await manager.screenshot({ path: info.outputPath("department-requests-dark.png"), animations: "disabled" });
    await requester.goto(route);
    await expect(requester.getByText(copy("common.not_found.title"), { exact: true })).toBeVisible();
    await expect(requester.locator(`a[href="${route}"]`)).toHaveCount(0);
    await reader.goto(url);
    await expect(row(reader)).toBeVisible();
    await expect(row(reader).getByRole("button")).toHaveCount(0);
    await resolver.goto(url);
    await expect(row(resolver)).toBeVisible();
    await row(resolver).getByRole("button").click();
    await expect(row(resolver)).not.toContainText(copy("department-requests.nobody"));
    await expect(row(resolver).getByRole("button")).toHaveCount(0);
    await expect(chip(resolver, "in_progress")).toContainText("1");
    const resolve = await api(resolver);
    const listed = () =>
      resolve<{ statuses: Status[]; results: { status: Status }[] }>(
        `departments/${department.id}/requests/?type=${type.id}`
      );
    const { statuses, results } = await listed();
    const waiting = statuses.find(({ standard }) => standard === "waiting_for_requester")!;
    const column = (status: Status) => resolver.getByRole("region", { name: status.label, exact: true });
    const card = (status: Status) => column(status).locator("[data-request-row]").filter({ hasText: title });
    await layoutTab(resolver, "kanban").click();
    await expect(card(results[0].status)).toBeVisible();
    await screen(resolver, "department-requests-board");
    if (!info.project.use.hasTouch) {
      await card(results[0].status).getByRole("link").dragTo(column(waiting));
      await expect(card(waiting)).toBeVisible();
      await expect.poll(async () => (await listed()).results[0].status.id).toBe(waiting.id);
    }
    await layoutTab(resolver, "calendar").click();
    await expect(row(resolver)).toBeVisible();
    await screen(resolver, "department-requests-calendar");
    await resolver.reload();
    await expect(layoutTab(resolver, "calendar")).toHaveAttribute("aria-selected", "true");
    await expect(row(resolver)).toBeVisible();
    await resolve(`requests/${ticket.id}/release/`, {});
  } finally {
    if (ticket) await send(`requests/${ticket.id}/cancel/`, {});
    await Promise.all(grants.map((grant) => access(`grants/${grant.id}/`, {}, "DELETE")));
    if (published) await manage(base + "retire/", {});
    else await manage(base, {}, "DELETE");
  }
});
