// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import {
  addStep,
  answerTo,
  flowsPath,
  publish,
  setting,
  showRun,
  startFromNothing,
  write,
} from "./automation-helpers.js";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

/** The account that automations write as. */
const AUTOMATION = "00000000-0000-4000-8000-00006175746f";
type Identified = { id: string };
type Ticket = Identified & { number: string };
type Run = { item: { id: string; ref: string } | null; status: string };
type Comment = { actor: string; comment_stripped: string; pz: { private: boolean } };

const rulesPath = "/api/pz/automation/rules/";
const optionsPath = "/api/pz/automation/options/";

async function get<T>(page: Page, path: string) {
  const response = await page.request.get(path);
  expect(response.ok(), path).toBe(true);
  return (await response.json()) as T;
}

async function client(page: Page) {
  const { csrf_token } = await get<{ csrf_token: string }>(page, "/auth/get-csrf-token/");
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  return async function send<T = Identified>(path: string, data: object = {}, method = "POST"): Promise<T> {
    const response = await page.request.fetch("/api/pz/" + path, { method, headers, data });
    expect(response.ok(), method + " " + path + " " + (await response.text())).toBe(true);
    return response.status() === 204 ? (undefined as T) : ((await response.json()) as T);
  };
}

async function operations(page: Page) {
  const { results } = await get<{ results: (Identified & { code: string; name: { label: string } })[] }>(
    page,
    "/api/pz/departments/"
  );
  const department = results.find(({ code }) => code === "OPS");
  if (!department) throw new Error("Cedar needs the Operations department");
  return department;
}

test("a department manager builds an automation and the worker adds a private note to the submitted request", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(210_000);
  const manager = await visit("department");
  const admin = await visit("admin");
  const member = await visit("member");
  const department = await operations(manager);
  const manage = await client(manager);
  const grantAccess = await client(admin);
  const asRequester = await client(member);
  const { id: requesterId } = await get<Identified>(member, "/api/users/me/");
  const { results: roles } = await get<{ results: (Identified & { key: string })[] }>(
    admin,
    "/api/pz/roles/?per_page=100"
  );
  const requester = roles.find(({ key }) => key === "requester");
  if (!requester) throw new Error("Cedar needs the Requester role");
  const suffix = randomUUID().slice(0, 8);
  const name = { en: "Equipment " + suffix, ar: "معدات " + suffix };
  const title = (arabic ? "متابعة شراء المعدات " : "Prepare an equipment order ") + suffix;
  const note = (arabic ? "راجع المخزون " : "Check the inventory ") + suffix;
  const type = await manage(`departments/${department.id}/request-types/`, {
    name,
    icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
  });
  const base = `request-types/${type.id}/`;
  const reason = "Cedar department automation test";
  const query = `?department=${department.id}`;
  const library = `${space}/automations/${query}`;
  let grant: Identified | undefined;
  let isPublished = false;
  let automation: Identified | undefined;
  let request: Ticket | undefined;
  try {
    await manage(
      base,
      {
        draft: {
          form: {
            sections: [
              {
                key: "details",
                title: name,
                questions: [
                  {
                    key: "purpose",
                    field_id: null,
                    type: "text",
                    label: { en: "Purpose", ar: "الغرض" },
                    help: { en: "", ar: "" },
                    required: false,
                    options: [],
                  },
                ],
              },
            ],
          },
          chain: { steps: [] },
        },
      },
      "PATCH"
    );
    grant = await grantAccess("grants/", {
      role: requester.id,
      place: { type: type.id },
      audience: [{ kind: "person", id: requesterId }],
      reason,
    });
    await manage(base + "publish/", { reason });
    isPublished = true;

    await manager.goto(`${space}/settings/departments/${department.id}/general`);
    const automationLink = manager.locator(`a[href="${library}"]`);
    await expect(automationLink).toHaveText(copy("automation.title"));
    await automationLink.press("Enter");
    const flow = await startFromNothing(manager);
    automation = flow;
    expect(flow.place).toEqual({ department: department.id });
    const start = manager.locator('[data-kind="request_submitted"]');
    await expect(start).toBeVisible();
    await start.press("Enter");
    await setting(manager, "type").getByRole("button").click();
    await manager.getByRole("option", { name: name[arabic ? "ar" : "en"], exact: true }).click();
    await addStep(manager, "request_note");
    await manager.getByRole("textbox", { name: copy("flow.name"), exact: true }).fill(title);

    // Nothing is published while a setting is missing. The list leads to it.
    const [invalid] = await Promise.all([
      answerTo(manager, `${flowsPath}${flow.id}/publish/`, "POST"),
      button(manager, "flow.publish.do").press("Enter"),
    ]);
    expect(invalid.status()).toBe(400);
    expect(await invalid.json()).toMatchObject({ code: "has_problems" });
    const problems = manager.getByRole("dialog", { name: copy("flow.problems.title"), exact: true });
    await problems.getByRole("button").first().press("Enter");
    const text = setting(manager, "text").getByRole("textbox");
    // On a phone the keyboard would hide what the setting is about, so it is only shown.
    if (size(manager) === "phone") await expect(text).toBeInViewport();
    else await expect(text).toBeFocused();
    await write(manager, "text", note);
    await screen(manager, "department-automation-editor");
    await manager.screenshot({ path: testInfo.outputPath("department-automation-editor.png"), animations: "disabled" });
    const published = await publish(manager, flow.id);
    expect(published).toMatchObject({ name: title, state: "on" });
    expect(published.graph.nodes.map(({ kind }) => kind)).toEqual(["request_submitted", "request_note"]);
    expect(published.graph.nodes[0].params).toMatchObject({ type: type.id });

    const [options] = await Promise.all([
      member.waitForResponse(
        (response) => new URL(response.url()).pathname === optionsPath && response.request().method() === "GET"
      ),
      member.goto(library),
    ]);
    expect(options.ok()).toBe(true);
    expect(await options.text()).not.toContain(department.id);
    await expect(
      member.getByText(copy("automation.unavailable"), { exact: true }).filter({ visible: true }).first()
    ).toBeVisible();
    await expect(button(member, "automation.new")).toHaveCount(0);
    await expect(member.locator("body")).not.toContainText(title);
    const scoped = await member.request.get(rulesPath + query);
    expect([403, 404]).toContain(scoped.status());
    expect(await scoped.text()).not.toContain(title);

    request = await asRequester<Ticket>("requests/", {
      type: type.id,
      title: (arabic ? "شراء حاسوب " : "Buy a laptop ") + suffix,
    });
    const ticket = request;
    const runs = `${flowsPath}${flow.id}/runs/`;
    const draftHistory = await get<{ results: Run[] }>(manager, runs);
    expect(draftHistory.results).toEqual([]);
    await asRequester(`requests/${ticket.id}/submit/`);
    await expect
      .poll(
        async () => {
          const { results } = await get<{ results: Run[] }>(manager, runs);
          return results.filter(({ item }) => item?.id === ticket.id).map(({ status }) => status);
        },
        {
          timeout: 90_000,
          intervals: [500, 1000, 2000, 3000],
          message: "Cedar’s worker must complete the automation of the department",
        }
      )
      .toEqual(["done"]);
    const commentsPath = `/api/pz/requests/${ticket.id}/comments/`;
    const managerComments = await get<{ results: Comment[] }>(manager, commentsPath);
    expect(managerComments.results).toEqual([
      expect.objectContaining({
        // What an automation writes comes from Automation, not from its owner.
        actor: AUTOMATION,
        comment_stripped: note,
        pz: expect.objectContaining({ private: true }),
      }),
    ]);
    const requesterComments = await get<{ results: Comment[] }>(member, commentsPath);
    expect(requesterComments.results).toEqual([]);

    await manager.reload();
    await showRun(manager);
    await screen(manager, "department-automation-run");
    await manager.screenshot({ path: testInfo.outputPath("department-automation-run.png"), animations: "disabled" });
  } finally {
    const cleanup: Promise<unknown>[] = [];
    if (automation) cleanup.push(manage(`automation/flows/${automation.id}/`, {}, "DELETE"));
    if (request) cleanup.push(asRequester(`requests/${request.id}/cancel/`));
    await Promise.all(cleanup);
    if (grant) await grantAccess(`grants/${grant.id}/`, {}, "DELETE");
    if (isPublished) await manage(base + "retire/");
    else await manage(base, {}, "DELETE");
  }
});

/* eslint-disable no-await-in-loop -- Tabs and themes are visited in order on the same page. */
test("department settings tabs and organization settings respect each role", async ({ visit }, testInfo) => {
  test.setTimeout(210_000);
  const manager = await visit("department");
  const department = await operations(manager);
  const root = `${space}/settings/departments/${department.id}`;
  const tabs = [
    { key: "general", label: "units.settings.tabs.general", content: "units.settings.names" },
    { key: "folders", label: "units.settings.tabs.folders", content: "units.settings.folders_about" },
    { key: "statuses", label: "settings.pages.statuses", content: "statuses.about" },
    { key: "labels", label: "settings.pages.labels", content: "labels.department" },
  ];
  for (const theme of ["light", "dark"] as const) {
    await manager.emulateMedia({ colorScheme: theme });
    await manager.goto(root + "/general");
    await expect(manager.locator("html")).toHaveAttribute("data-theme", theme);
    const list = manager.getByRole("tablist", { name: copy("units.settings.title"), exact: true });
    for (const { key, label, content } of tabs) {
      const tab = list.getByRole("tab", { name: copy(label), exact: true });
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true");
      await expect(manager).toHaveURL(new RegExp(`/${key}/?$`));
      const heading = manager.getByRole("heading", { name: copy(content), exact: true });
      const explanation = manager.getByText(copy(content), { exact: true });
      await expect(key === "general" ? heading : explanation).toBeVisible();
      const file = `department-settings-${key}-${theme}`;
      await screen(manager, file);
      await manager.screenshot({ path: testInfo.outputPath(file + ".png"), animations: "disabled" });
    }
    await expect(manager.locator(`a[href="${space}/automations/?department=${department.id}"]`)).toBeVisible();
  }

  const member = await visit("member");
  const admin = await visit("admin");
  await member.goto(root + "/general");
  const denied = member.getByRole("heading", { name: copy("shell.no_access"), exact: true });
  await expect(denied).toBeVisible();
  await expect(member.getByRole("tablist", { name: copy("units.settings.title"), exact: true })).toHaveCount(0);
  await member.goto(`${space}/settings/departments/${randomUUID()}/general`);
  await expect(denied).toBeVisible();
  await admin.goto(root + "/general");
  await expect(admin.getByRole("heading", { name: copy("units.settings.names"), exact: true })).toBeVisible();
  await expect(admin.getByRole("tablist", { name: copy("units.settings.title"), exact: true })).toHaveCount(0);
  await expect(admin.locator(`a[href="${space}/automations/?department=${department.id}"]`)).toHaveCount(0);
  for (const [key, content] of [
    ["statuses", "statuses.about"],
    ["labels", "labels.organization"],
  ]) {
    await admin.goto(`${space}/settings/${key}`);
    await expect(admin.getByText(copy(content), { exact: true })).toBeVisible();
  }
});
/* eslint-enable no-await-in-loop */
