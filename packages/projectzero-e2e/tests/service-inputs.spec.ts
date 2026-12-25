// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

type Named = { id: string };
type Rating = { score: number; comment: string; editable_until: string };

async function api(page: Page) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function call<T = Named>(url: string, data?: object, method = data ? "POST" : "GET"): Promise<T> {
    const response = await page.request.fetch("/api/pz/" + url, { headers, method, data });
    expect(response.ok(), url + " " + (await response.text())).toBe(true);
    return response.status() === 204 ? (undefined as T) : response.json();
  };
}

test("a manager sets working minutes and a requester rates the resolution, including after closing", async ({
  visit,
}, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(225_000);
  const manager = await visit("department");
  const requester = await visit("member");
  const admin = await visit("admin");
  const manage = await api(manager);
  const send = await api(requester);
  const access = await api(admin);
  const { results } = await manage<{ results: (Named & { code: string })[] }>("departments/");
  const department = results.find((d) => d.code === "OPS")!;
  const roles = await access<{ results: (Named & { key: string })[] }>("roles/?per_page=100");
  const suffix = randomUUID().slice(0, 8);
  const name = { en: "Service desk " + suffix, ar: "خدمة الموظفين " + suffix };
  const title = (ar ? "إصلاح الشاشة " : "Repair monitor ") + suffix;
  const type = await manage("departments/" + department.id + "/request-types/", {
    name,
    icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
  });
  const base = `request-types/${type.id}/`;
  const targets = { none: { response: 45, resolution: 120 }, urgent: { response: 10 } };
  let published = false;
  let grant: Named | undefined;
  try {
    const question = {
      key: "details",
      type: "text",
      field_id: null,
      label: { en: "Screen", ar: "الشاشة" },
      help: { en: "", ar: "" },
      required: false,
      options: [],
    };
    const draft = {
      form: { sections: [{ key: "service", title: name, questions: [question] }] },
      chain: { steps: [] },
      targets: ar ? targets : { urgent: targets.urgent },
    };
    await manage(base, { draft }, "PATCH");
    const requesterId = (await (await requester.request.get("/api/users/me/")).json()).id;
    grant = await access("grants/", {
      place: { type: type.id },
      role: roles.results.find((r) => r.key === "requester")!.id,
      audience: [{ kind: "person", id: requesterId }],
      reason: "Cedar service report",
    });
    await manager.goto(`${space}/departments/OPS/request-types/${type.id}/?tab=targets`);
    const table = manager.getByRole("table", { name: copy("request-types.tab.targets") });
    await expect(table).toBeVisible();
    if (ar) {
      await expect(table.getByRole("textbox")).toHaveCount(0);
      await expect(table.getByText("120", { exact: true })).toBeVisible();
    } else {
      const minutes = (goal: string) =>
        table.getByRole("textbox", {
          name: copy("request-types.targets.minutes")
            .replace("{goal}", copy("request-types.targets." + goal))
            .replace("{priority}", copy("filters.priority.none")),
          exact: true,
        });
      await minutes("response").fill("0");
      await expect(table).toContainText(copy("request-types.targets.invalid"));
      await minutes("response").fill("45");
      await minutes("response").press("Tab");
      await minutes("resolution").fill("120");
      await minutes("resolution").press("Tab");
      await expect
        .poll(async () => (await manage<{ draft: { targets: object } }>(base)).draft.targets)
        .toEqual(targets);
      await manager.reload();
      await expect(minutes("resolution")).toHaveValue("120");
    }
    await screen(manager, "service-time-targets");
    expect((await requester.request.get("/api/pz/" + base)).status()).toBe(404);
    await manage(base + "publish/", { reason: "Cedar service report" });
    published = true;
    const ticket = await send("requests/", { type: type.id, title });
    const path = "requests/" + ticket.id + "/";
    await send(path + "submit/", {});
    await manage(path + "resolve/", {});
    const { pz } = await send<{ pz: { number: string; actions: string[] } }>(path);
    expect(pz.actions).toContain("rate");
    const url = `${space}/browse/${pz.number}/`;
    await requester.goto(url);
    await expect(requester.getByText(copy("to-resolve.fixed.title"), { exact: true })).toBeVisible();
    const stars = requester.getByRole("radiogroup", { name: copy("requests.rating.ask") });
    const star = (number: number) => stars.getByRole("radio").nth(number - 1);
    await expect(stars.getByRole("radio")).toHaveCount(5);
    await star(4).press("Space");
    await expect(star(4)).toBeChecked();
    const comment = requester.getByRole("textbox", { name: copy("requests.rating.comment") });
    const text = (ar ? "عادت الشاشة للعمل " : "Screen works again ") + suffix;
    await comment.fill(text);
    await screen(requester, "service-rating");
    const submit = async (key: string) => {
      const [saved] = await Promise.all([
        requester.waitForResponse(
          (r) => new URL(r.url()).pathname === "/api/pz/" + path + "rating/" && r.request().method() === "POST"
        ),
        button(requester, key).press("Enter"),
      ]);
      expect(saved.ok(), await saved.text()).toBe(true);
      return (await saved.json()).pz.rating as Rating;
    };
    const first = await submit("requests.rating.send");
    expect(first).toMatchObject({ score: 4, comment: text });
    await expect(button(requester, "requests.rating.change")).toBeVisible();
    await send(path + "confirm/", {});
    await requester.reload();
    await button(requester, "requests.rating.change").press("Enter");
    await expect(star(4)).toBeChecked();
    await expect(comment).toHaveValue(text);
    await star(4).press("ArrowDown");
    await expect(star(5)).toBeChecked();
    const updated = await submit("requests.rating.save");
    expect(updated).toMatchObject({ score: 5, comment: text, editable_until: first.editable_until });
    await manager.goto(url);
    await expect(manager.getByText(text, { exact: true })).toBeVisible();
    await expect(button(manager, "requests.rating.change")).toHaveCount(0);
    await expect(manager.getByRole("radiogroup", { name: copy("requests.rating.ask") })).toHaveCount(0);
    await screen(manager, "service-rating-manager");
  } finally {
    if (grant) await access("grants/" + grant.id + "/", {}, "DELETE");
    if (published) await manage(base + "retire/", {});
    else await manage(base, {}, "DELETE");
  }
});
