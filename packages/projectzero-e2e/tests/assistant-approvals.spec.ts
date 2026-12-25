// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Locator, Page } from "@playwright/test";
import { button, copy, expect, language, openAssistant, screen, space, test } from "./helpers.js";

type Identified = { id: string };
type Ticket = Identified & { number: string };
type Approval = Identified & { pz: { assignment: Identified & { decision?: { comment: string } } } };

async function get<T>(page: Page, path: string) {
  const response = await page.request.get(path);
  expect(response.ok(), path).toBe(true);
  return (await response.json()) as T;
}

async function client(page: Page) {
  const { csrf_token } = await get<{ csrf_token: string }>(page, "/auth/get-csrf-token/");
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function write<T = Identified>(path: string, data: object = {}, method = "POST"): Promise<T> {
    const response = await page.request.fetch("/api/pz/" + path, { method, headers, data });
    expect(response.ok(), method + " " + path + " " + (await response.text())).toBe(true);
    return response.status() === 204 ? (undefined as T) : ((await response.json()) as T);
  };
}

async function queue(page: Page, decided = false) {
  const answer = await get<{ results: Approval[] }>(
    page,
    "/api/pz/me/approvals/?per_page=100&decided=" + Number(decided)
  );
  return answer.results;
}

async function ask(page: Page, question: string) {
  const panel = await openAssistant(page);
  await panel.getByRole("textbox", { name: copy("assistant.field"), exact: true }).fill(question);
  await button(panel, "assistant.send").press("Enter");
  return panel;
}

async function confirmOne(page: Page, plan: Locator) {
  const name = language() === "ar" ? "تأكيد إجراء واحد" : "Confirm 1 action";
  const [confirmed] = await Promise.all([
    page.waitForResponse(
      (response) =>
        response.request().method() === "POST" && new URL(response.url()).pathname === "/api/pz/assistant/run/"
    ),
    plan.getByRole("button", { name, exact: true }).press("Enter"),
  ]);
  expect(confirmed.ok()).toBe(true);
  const { results } = (await confirmed.json()) as {
    results: {
      n: number;
      state: string;
      code: string | null;
      message: string;
      thing: (Identified & { ref: string }) | null;
    }[];
  };
  expect(results).toHaveLength(1);
  return results[0];
}

test("the assistant confirms only selected requests and refuses an approval already taken by another person", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const manager = await visit("department");
  const alternate = await visit("admin");
  const page = await visit("member");
  const manage = await client(manager);
  const other = await client(alternate);
  const { results: departments } = await get<{ results: (Identified & { code: string })[] }>(
    manager,
    "/api/pz/departments/"
  );
  const department = departments.find(({ code }) => code === "OPS")!;
  const { results: roles } = await get<{ results: (Identified & { key: string })[] }>(
    alternate,
    "/api/pz/roles/?per_page=100"
  );
  const requester = roles.find(({ key }) => key === "requester")!;
  const person = async (actor: Page) => ({ kind: "person", id: (await get<Identified>(actor, "/api/users/me/")).id });
  const suffix = randomUUID().slice(0, 8);
  const name = { en: "Travel " + suffix, ar: "سفر " + suffix };
  const type = await manage("departments/" + department.id + "/request-types/", {
    name,
    icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
  });
  const base = "request-types/" + type.id + "/";
  let grant: Identified | undefined;
  let published = false;
  const requests: Ticket[] = [];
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
    const step = {
      key: "budget",
      name: { en: "Budget", ar: "الميزانية" },
      rule: "any",
      approvers: [await person(page), await person(alternate)],
    };
    await manage(
      base,
      {
        draft: {
          form: { sections: [{ key: "details", title: name, questions: [question] }] },
          chain: { steps: [step] },
        },
      },
      "PATCH"
    );
    grant = await other("grants/", {
      role: requester.id,
      place: { type: type.id },
      audience: [await person(manager)],
      reason: "Cedar approval test",
    });
    await manage(base + "publish/", { reason: "Cedar approval test" });
    published = true;
    const submit = async (title: string) => {
      const draft = await manage<Ticket>("requests/", { type: type.id, title: title + suffix });
      requests.push(draft);
      await manage("requests/" + draft.id + "/submit/");
      return draft;
    };
    // Ask the author for a draft first. Sending needs its own selection, even when all fields are filled.
    const author = await ask(manager, arabic ? "أحتاج " + name.ar : "I need " + name.en);
    await button(author, "assistant.review").press("Enter");
    const proposal = manager
      .getByRole("dialog")
      .filter({ has: manager.getByRole("list", { name: copy("assistant.plan") }) });
    await expect(proposal.locator('[data-action-kind="request.draft"]')).toBeVisible();
    await expect(proposal.locator('[data-action-kind="request.send"]').getByRole("checkbox")).not.toBeChecked();
    const requestTitle = (arabic ? "تذاكر " : "Tickets ") + suffix;
    await proposal.getByRole("textbox", { name: copy("assistant.request.title"), exact: true }).fill(requestTitle);
    await screen(manager, "assistant-request-draft");
    const saved = await confirmOne(manager, proposal);
    expect(saved.state).toBe("done");
    const first = { id: saved.thing!.id, number: saved.thing!.ref! };
    requests.push(first);
    expect((await queue(page)).some((row) => row.id === first.id)).toBe(false);
    await manage("requests/" + first.id + "/submit/");
    const second = await submit(arabic ? "فندق " : "Hotel ");
    const panel = await ask(page, arabic ? "ما الطلبات التي تنتظر موافقتي؟" : "What requests do I need to approve?");
    const pending = panel.locator("[data-approval-queue]");
    const select = async (request: Ticket) => {
      const checkbox = pending.getByRole("checkbox", { name: new RegExp("^" + request.number + "\\b") });
      await checkbox.check();
      await expect(pending.locator(`a[href="${space}/browse/${request.number}/"]`)).toBeVisible();
    };
    await select(first);
    await select(second);
    await pending.locator("[data-review-approvals]").press("Enter");
    await button(panel, "assistant.review").press("Enter");
    const plan = page.getByRole("dialog").filter({ has: page.getByRole("list", { name: copy("assistant.plan") }) });
    const rows = plan.locator("[data-plan-action]");
    await expect(rows).toHaveCount(2);
    await expect(rows.first()).toContainText(first.number);
    await expect(rows.last()).toContainText(second.number);
    const comment = arabic ? "راجعت الميزانية" : "I checked the budget";
    await rows.first().locator("input[data-approval-comment]").fill(comment);
    await rows.last().getByRole("checkbox").press("Space");
    await expect(rows.last().getByRole("checkbox")).not.toBeChecked();
    expect((await queue(page)).map(({ id }) => id)).toEqual(expect.arrayContaining([first.id, second.id]));
    await screen(page, "assistant-approvals-review");
    expect(await confirmOne(page, plan)).toMatchObject({
      n: 1,
      state: "done",
      thing: { id: first.id, ref: first.number },
    });
    await expect(rows.last()).toContainText(copy("assistant.window.not_checked"));
    const decisions = await queue(page, true);
    expect(decisions.find(({ id }) => id === first.id)?.pz.assignment.decision?.comment).toBe(comment);
    expect((await queue(page)).some(({ id }) => id === second.id)).toBe(true);

    await page.keyboard.press("Escape");
    await expect(plan).toBeHidden();
    await ask(page, (arabic ? "وافق على " : "Approve ") + second.number);
    await button(panel, "assistant.review").last().press("Enter");
    await expect(rows).toHaveCount(1);
    await expect(rows.first()).toContainText(second.number);
    const taken = (await queue(alternate)).find(({ id }) => id === second.id)!;
    await other("approvals/" + taken.pz.assignment.id + "/decide/", { decision: "approve" });
    const stale = await confirmOne(page, plan);
    expect(stale).toMatchObject({ state: "failed", code: "approval_changed", thing: null });
    await expect(rows.first()).toContainText(stale.message);
    expect((await queue(page)).some(({ id }) => id === second.id)).toBe(false);
    expect((await queue(page, true)).some(({ id }) => id === second.id)).toBe(false);
  } finally {
    await Promise.all(requests.map(({ id }) => manage("requests/" + id + "/cancel/")));
    if (grant) await other("grants/" + grant.id + "/", {}, "DELETE");
    if (published) await manage(base + "retire/");
    else await manage(base, {}, "DELETE");
  }
});

test("a summary is private until an edited comment is checked and confirmed", async ({ visit }, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const projects = await get<(Identified & { identifier: string })[]>(page, "/api/workspaces" + space + "/projects/");
  const project = projects.find((item) => item.identifier === "ORC")!;
  const items = "/api/workspaces" + space + "/projects/" + project.id + "/issues/";
  const { csrf_token } = await get<{ csrf_token: string }>(page, "/auth/get-csrf-token/");
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const fixture = await page.request.post(items, {
    headers,
    data: { name: "Review " + randomUUID().slice(0, 6), priority: "low" },
  });
  expect(fixture.status()).toBe(201);
  const item = (await fixture.json()) as Identified & { sequence_id: number };
  const ref = "ORC-" + item.sequence_id;
  const detail = items + item.id + "/";
  try {
    const panel = await ask(page, (arabic ? "لخص " : "Summarize ") + ref);
    const answer = panel.locator("[data-summary-answer]");
    await expect(answer).toContainText("printer");
    await expect(button(answer, "assistant.summary.copy")).toBeVisible();
    await button(answer, "assistant.summary.add").press("Enter");
    const plan = page.getByRole("dialog").filter({ has: page.getByRole("list", { name: copy("assistant.plan") }) });
    const row = plan.locator('[data-action-kind="item.comment"]');
    const checkbox = row.getByRole("checkbox");
    await expect(checkbox).not.toBeChecked();
    await row.getByRole("textbox").fill("Edited summary for " + ref);
    await checkbox.press("Space");
    await screen(page, "assistant-comment-review");
    expect(await confirmOne(page, plan)).toMatchObject({ state: "done", thing: { id: item.id } });
    await page.keyboard.press("Escape");
    await expect(plan).toBeHidden();
    await ask(page, (arabic ? "غير أولوية " : "Set high priority for ") + ref + (arabic ? " إلى عالية" : ""));
    await button(panel, "assistant.review").last().press("Enter");
    await expect(plan.locator('[data-action-kind="item.change"]')).toContainText(ref);
    expect((await get<{ priority: string }>(page, detail)).priority).toBe("low");
    expect(await confirmOne(page, plan)).toMatchObject({ state: "done" });
    expect((await get<{ priority: string }>(page, detail)).priority).toBe("high");
  } finally {
    expect((await page.request.delete(detail, { headers })).status()).toBe(204);
  }
});
