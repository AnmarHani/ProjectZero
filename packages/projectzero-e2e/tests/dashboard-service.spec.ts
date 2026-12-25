// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Locator, Page } from "@playwright/test";
import { askQuestion, button, copy, expect, language, screen, space, test, widgetSource } from "./helpers.js";

type Identified = { id: string };
type CardData = {
  error: { code: string; message: string } | null;
  total: { count: number; values: (string | number)[]; combined: string | null };
  rows?: { name: string; approval_step: { number: number } }[];
  report_note?: string;
};
const root = "/api/pz/";

async function api(page: Page) {
  const csrf = await page.request.get("/auth/get-csrf-token/");
  expect(csrf.ok()).toBe(true);
  const { csrf_token } = (await csrf.json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function call<T = Identified>(path: string, data?: object, method = data ? "POST" : "GET"): Promise<T> {
    const response = await page.request.fetch(root + path, { headers, method, data });
    expect(response.ok(), `${method} ${path} ${await response.text()}`).toBe(true);
    return response.status() === 204 ? (undefined as T) : response.json();
  };
}

const presets = {
  approval_queue: { kind: "task_list", spec: { source: "approval_steps", filters: { approval_state: "active" } } },
  service_deadlines: {
    kind: "bar",
    spec: { source: "service_targets", filters: { target_state__in: "at_risk,late" } },
  },
  on_time: { kind: "progress", spec: { source: "service_targets", combine: "divide" } },
  response_rate: { kind: "progress", spec: { source: "request_ratings", combine: "divide" } },
  satisfaction: { kind: "number", spec: { source: "request_ratings", measures: [{ fn: "avg", key: "rating_score" }] } },
};

async function addPreset(page: Page, dashboard: string, key: keyof typeof presets) {
  const title = copy(`dashboards.presets.${key}.question`);
  const expected = presets[key];
  const editor = await askQuestion(page, key);
  await expect(widgetSource(editor, expected.spec.source)).toBeVisible();
  const [saved] = await Promise.all([
    page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === `${root}${dashboard}cards/` && response.request().method() === "POST"
    ),
    button(editor, "dashboards.editor.save").click(),
  ]);
  expect(saved.status(), await saved.text()).toBe(201);
  const card = (await saved.json()) as Identified;
  expect(card).toMatchObject({ title, ...expected });
  await expect(editor).toBeHidden();
  return { path: `${dashboard}cards/${card.id}/`, widget: page.getByRole("region", { name: title, exact: true }) };
}

test("service reports show active approvals, completed targets and the eligible rating sample", async ({
  visit,
}, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(240_000);
  const department = await visit("department");
  const owner = await visit("manager");
  const requester = await visit("member");
  const admin = await visit("admin");
  const [manage, report, send, access] = await Promise.all([api(department), api(owner), api(requester), api(admin)]);
  const departments = await manage<{ results: (Identified & { code: string })[] }>("departments/");
  const ops = departments.results.find(({ code }) => code === "OPS")!;
  const [manager, member] = await Promise.all(
    [owner, requester].map(async (page) => (await (await page.request.get("/api/users/me/")).json()) as Identified)
  );
  const { results: roles } = await access<{ results: (Identified & { key: string })[] }>("roles/?per_page=100");
  const suffix = randomUUID().slice(0, 8);
  const title = (ar ? "تقرير الخدمة " : "Service report ") + suffix;
  const current = { en: "Service manager " + suffix, ar: "مدير الخدمة " + suffix };
  const future = { en: "Finance review " + suffix, ar: "المراجعة المالية " + suffix };
  const secret = "Private rating " + suffix;
  const typeName = { en: "Service check " + suffix, ar: "فحص الخدمة " + suffix };
  const types: { path: string; published: boolean }[] = [];
  const grants = new Set<string>();
  const requests: { path: string; resolved: boolean }[] = [];
  let dashboard: string | undefined;

  async function makeType(approvals: boolean) {
    const name = approvals ? current : typeName;
    const { id } = await manage(`departments/${ops.id}/request-types/`, {
      name,
      icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
    });
    const path = `request-types/${id}/`;
    const type = { path, published: false };
    types.push(type);
    const steps = approvals
      ? [current, future].map((stepName) => ({
          key: randomUUID(),
          name: stepName,
          rule: "any",
          approvers: [{ kind: "person", id: manager.id }],
        }))
      : [];
    const question = {
      key: "details",
      type: "text",
      field_id: null,
      label: { en: "Details", ar: "التفاصيل" },
      help: { en: "", ar: "" },
      required: false,
      options: [],
    };
    await manage(
      path,
      {
        draft: {
          form: { sections: [{ key: "service", title: name, questions: [question] }] },
          chain: { steps },
          ...(approvals ? {} : { targets: { none: { response: 120, resolution: 240 } } }),
        },
      },
      "PATCH"
    );
    await manage(path + "publish/", { reason: title });
    type.published = true;
    // The report actor sees only the fixture types, independently of other requests in Operations.
    async function grantType(roleKey: string, person: string) {
      const grant = await access("grants/", {
        place: { type: id },
        role: roles.find(({ key }) => key === roleKey)!.id,
        audience: [{ kind: "person", id: person }],
        reason: title,
      });
      const grantPath = `grants/${grant.id}/`;
      grants.add(grantPath);
      return grantPath;
    }
    const managerGrant = await grantType("manager", manager.id);
    await grantType("requester", member.id);
    return { id, managerGrant };
  }

  async function submit(type: string, subject: string) {
    const { id } = await send("requests/", { type, title: subject });
    const request = { path: `requests/${id}/`, resolved: false };
    requests.push(request);
    await send(request.path + "submit/", {});
    return request;
  }

  async function resolve(type: string, score: number) {
    const request = await submit(type, `${title} ${score}`);
    await report(request.path + "resolve/", {});
    request.resolved = true;
    if (score < 5) await send(request.path + "rating/", { score, comment: secret });
    return request;
  }

  try {
    const { id: approvalType } = await makeType(true);
    const { id: serviceType, managerGrant } = await makeType(false);
    const subject = (ar ? "طلب بحاجة إلى قرار " : "Request for a decision ") + suffix;
    await submit(approvalType, subject);
    const paused = await submit(serviceType, title + " paused");
    await report(paused.path + "status/", { status: "waiting_for_requester" });
    const resolved = [];
    for (const score of [1, 2, 3, 4, 5, 6]) {
      // eslint-disable-next-line no-await-in-loop -- Each request uses the same queue and its sequence counter.
      resolved.push(await resolve(serviceType, score));
    }

    const board = await report("dashboards/", { name: { en: title, ar: title } });
    dashboard = `dashboards/${board.id}/`;
    await owner.goto(`${space}/${dashboard}`);
    await button(owner, "dashboards.page.edit").first().click();
    const approvals = await addPreset(owner, dashboard, "approval_queue");
    const deadlines = await addPreset(owner, dashboard, "service_deadlines");
    const onTime = await addPreset(owner, dashboard, "on_time");
    const rate = await addPreset(owner, dashboard, "response_rate");
    const satisfaction = await addPreset(owner, dashboard, "satisfaction");
    await owner.reload();

    const data = (path: string) => report<CardData>(path + "data/", {});
    const queue = await data(approvals.path);
    const activeStep = `${subject} · ${ar ? current.ar : current.en}`;
    expect(queue.rows).toMatchObject([{ name: activeStep, approval_step: { number: 1 } }]);
    await expect(approvals.widget.getByRole("button", { name: new RegExp(activeStep) })).toBeVisible();
    await expect(approvals.widget).not.toContainText(ar ? future.ar : future.en);
    expect(await data(deadlines.path)).toMatchObject({ error: null, total: { count: 0 } });
    await expect(deadlines.widget).toContainText(copy("dashboards.nothing.service_targets"));
    expect(await data(onTime.path)).toMatchObject({
      error: null,
      total: { count: 12, values: ["12", 12], combined: "1" },
    });
    await expect(onTime.widget.getByRole("progressbar")).toBeVisible();

    await Promise.all(
      [rate, satisfaction].map(async ({ path, widget }) => {
        const hidden = await data(path);
        expect(hidden.error?.code).toBe("too_few_ratings");
        await expect(widget.getByText(hidden.error!.message, { exact: true })).toBeVisible();
      })
    );
    expect((await owner.request.get(root + satisfaction.path + "data.csv")).status()).toBe(409);
    await send(resolved[4].path + "rating/", { score: 5, comment: secret });
    await owner.reload();
    const [responseRate, average] = await Promise.all([data(rate.path), data(satisfaction.path)]);
    expect(responseRate).toMatchObject({
      error: null,
      total: { count: 6, values: ["5", 6], combined: "0.833333" },
    });
    expect(average).toMatchObject({ error: null, total: { count: 6, values: ["3"] } });
    const sample = ar ? "5 من 6" : "5 of 6";
    // Where a widget is low, its note is the label of a sign beside the title.
    const said = (widget: Locator) => widget.getByText(sample).or(widget.getByRole("img", { name: sample }));
    await Promise.all([rate, satisfaction].map(({ widget }) => expect(said(widget).first()).toBeVisible()));
    await expect(rate.widget.getByRole("progressbar")).toBeVisible();
    await expect(satisfaction.widget.getByRole("button", { name: "3", exact: true })).toBeVisible();
    await screen(owner, "dashboard-service-reports");
    const exported = await owner.request.get(root + satisfaction.path + "data.csv");
    expect(exported.ok()).toBe(true);
    const csv = await exported.text();
    expect(csv).toContain(sample);
    expect(csv).not.toContain(secret);

    await access(managerGrant, {}, "DELETE");
    grants.delete(managerGrant);
    await owner.reload();
    const revoked = await data(satisfaction.path);
    expect(revoked.error?.code).toBe("too_few_ratings");
    await expect(satisfaction.widget.getByText(revoked.error!.message, { exact: true })).toBeVisible();
    await expect(said(satisfaction.widget)).toHaveCount(0);
    expect((await owner.request.get(root + satisfaction.path + "data.csv")).status()).toBe(409);
  } finally {
    const cancelled = await Promise.allSettled(
      requests.map(async ({ path, resolved }) => {
        if (resolved) await send(path + "reopen/", {});
        await send(path + "cancel/", {});
      })
    );
    const removed = await Promise.allSettled([
      ...[...grants].map((path) => access(path, {}, "DELETE")),
      ...types.map(({ path, published }) => (published ? manage(path + "retire/", {}) : manage(path, {}, "DELETE"))),
      ...(dashboard ? [report(dashboard, {}, "DELETE")] : []),
    ]);
    expect.soft([...cancelled, ...removed].filter(({ status }) => status === "rejected")).toEqual([]);
  }
});
