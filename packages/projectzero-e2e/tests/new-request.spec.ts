// SPDX-License-Identifier: AGPL-3.0-only

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { copy, expect, language, screen, space, test } from "./helpers.js";

type Named = { id: string };

const escaped = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

async function api(page: Page) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function call<T = Named>(path: string, data?: object, method = data ? "POST" : "GET"): Promise<T> {
    const response = await page.request.fetch("/api/pz/" + path, { headers, method, data });
    expect(response.ok(), method + " " + path + " " + (await response.text())).toBe(true);
    return response.status() === 204 ? (undefined as T) : await response.json();
  };
}

test("a person sends a request through the New request window", async ({ visit }) => {
  test.setTimeout(180_000);
  const manager = await visit("department");
  const admin = await visit("admin");
  const requester = await visit("member");
  const manage = await api(manager);
  const access = await api(admin);
  const roles = await access<{ results: (Named & { key: string })[] }>("roles/?per_page=100");
  const departments = await manage<{ results: (Named & { code: string })[] }>("departments/");
  const department = departments.results.find(({ code }) => code === "OPS")!;
  const suffix = randomUUID().slice(0, 8);
  const arabic = language() === "ar";
  const name = { en: "Chairs " + suffix, ar: "كراسي " + suffix };
  const type = await manage(`departments/${department.id}/request-types/`, {
    name,
    icon: { in_use: "icon", icon: { name: "armchair", color: "#52606d" } },
  });
  const base = `request-types/${type.id}/`;
  const reason = "Cedar new request window test";
  const me = (await (await requester.request.get("/api/users/me/")).json()) as Named;
  let grant: Named | undefined;
  let published = false;
  let sent: string | undefined;
  try {
    const question = {
      key: "how_many",
      field_id: null,
      type: "text",
      label: { en: "How many", ar: "العدد" },
      help: { en: "", ar: "" },
      required: true,
      options: [],
    };
    await manage(
      base,
      { draft: { form: { sections: [{ key: "details", title: name, questions: [question] }] }, chain: { steps: [] } } },
      "PATCH"
    );
    grant = await access("grants/", {
      role: roles.results.find((role) => role.key === "requester")!.id,
      place: { type: type.id },
      audience: [{ kind: "person", id: me.id }],
      reason,
    });
    await manage(base + "publish/", { reason });
    published = true;

    await requester.goto(space + "/");
    // The panel "What do you need" on Home finds every type that the person may send.
    await requester.getByPlaceholder(copy("new-request.search_types")).fill(name[language()]);
    await requester.getByRole("option").filter({ hasText: name[language()] }).click();
    const window = requester.getByRole("dialog");
    const title = (arabic ? "كراسي للشرفة " : "Chairs for the terrace ") + suffix;
    await window.getByRole("textbox").first().fill(title);
    await window.getByRole("textbox", { name: arabic ? "العدد" : "How many" }).fill("12");
    await screen(requester, "new-request-window");
    const submitted = requester.waitForResponse(
      (response) => /\/requests\/[0-9a-f-]+\/submit\/$/.test(response.url()) && response.request().method() === "POST"
    );
    await window.getByRole("button", { name: copy("new-request.send"), exact: true }).click();
    const answer = await submitted;
    expect(answer.ok()).toBe(true);
    sent = answer.url().split("/requests/")[1].split("/")[0];
    const [before, after] = copy("new-request.sent").split("{number}").map(escaped);
    await expect(requester.getByText(new RegExp(`${before}\\S+${after}`))).toBeVisible();
    const kept = await (await api(requester))<{ name: string }>(`requests/${sent}/`);
    expect(kept.name).toBe(title);
  } finally {
    if (sent) await (await api(requester))(`requests/${sent}/cancel/`, {});
    if (grant) await access(`grants/${grant.id}/`, {}, "DELETE");
    if (published) await manage(base + "retire/", {});
    else await manage(base, {}, "DELETE");
  }
});
