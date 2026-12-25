// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import {
  addStep,
  answerTo,
  flowsPath,
  publish,
  showRun,
  startFromNothing,
  write,
  type Flow,
} from "./automation-helpers.js";
import { button, copy, expect, headersFor, language, planeCopy, screen, space, test } from "./helpers.js";

const projectsPath = `/api/workspaces${space}/projects/`;
const rulesPath = "/api/pz/automation/rules/";

type Run = { item: { id: string; ref: string } | null; status: string };

test("a manager builds an automation for a project and the worker comments on a new work item", async ({
  visit,
}, testInfo) => {
  const arabic = language() === "ar";
  test.skip(testInfo.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(210_000);
  const manager = await visit("manager");
  const member = await visit("member");
  const projects = (await (await manager.request.get(projectsPath)).json()) as { id: string; identifier: string }[];
  const project = projects.find((row) => row.identifier === "ORC");
  if (!project) throw new Error("Cedar needs ORC for the automation test");
  const itemPath = `${projectsPath}${project.id}/issues/`;
  const library = `${space}/automations/`;
  const scoped = `${library}?project=${project.id}`;
  const suffix = randomUUID().slice(0, 10);
  const title = (arabic ? "تنبيه عند إنشاء عنصر " : "New work reminder ") + suffix;
  const comment = (arabic ? "يرجى مراجعة تاريخ الاستحقاق " : "Please check the due date ") + suffix;
  const itemTitle = (arabic ? "مراجعة خطة التسليم " : "Review delivery plan ") + suffix;
  const headers = await headersFor(manager);
  const automationRow = (name: string) =>
    manager.locator("[data-automation]").filter({ has: manager.getByText(name, { exact: true }) });
  const row = automationRow(title);
  const isOn = (name: string) =>
    automationRow(name).getByRole("switch", {
      name: copy("automation.switch").replace("{name}", name),
      exact: true,
    });
  const capture = async (name: string) => {
    await screen(manager, "automations-" + name);
    await manager.screenshot({ path: testInfo.outputPath(`automations-${name}.png`), animations: "disabled" });
  };

  let flow: string | undefined;
  let duplicate: string | undefined;
  let item: string | undefined;
  try {
    if (!arabic) {
      await manager.goto(`${space}/settings/projects/${project.id}/automations/`);
      const link = manager.getByRole("link", { name: copy("automation.project.all"), exact: true });
      await expect(link).toHaveAttribute("href", library);
    }
    await manager.goto(scoped);
    const { id, place } = await startFromNothing(manager);
    flow = flowsPath + id + "/";
    expect(place).toEqual({ project: project.id });
    await manager.locator('[data-kind="task_created"]').press("Enter");
    await addStep(manager, "task_comment");
    await write(manager, "text", comment);
    await capture("editor");
    await manager.getByRole("textbox", { name: copy("flow.name"), exact: true }).fill(title);
    const published = await publish(manager, id);
    expect(published).toMatchObject({ name: title, state: "on" });
    expect(published.graph.nodes.map(({ kind }) => kind)).toEqual(["task_created", "task_comment"]);
    expect(published.graph.nodes[1].params).toMatchObject({ text: comment });
    expect(published.graph.edges).toHaveLength(1);

    await manager.goto(library);
    const search = manager.getByLabel(copy("automation.search"), { exact: true });
    await search.fill("absent-" + suffix);
    await expect(manager.getByText(copy("automation.no_match"), { exact: true })).toBeVisible();
    await expect(row).toHaveCount(0);
    await search.fill(suffix);
    await expect(row).toBeVisible();
    await expect(isOn(title)).toBeChecked();
    await expect(row).toContainText(copy("automation.no_runs"));

    // A fresh member page loads the app and then asks which projects they can manage.
    const [options] = await Promise.all([
      member.waitForResponse(
        (response) =>
          new URL(response.url()).pathname === "/api/pz/automation/options/" && response.request().method() === "GET",
        { timeout: 60_000 }
      ),
      member.goto(scoped),
    ]);
    expect(options.ok()).toBe(true);
    const places = (await options.json()) as { projects: { id: string }[] };
    expect(places.projects.map((p) => p.id)).not.toContain(project.id);
    await expect(
      member.getByText(copy("automation.unavailable"), { exact: true }).filter({ visible: true }).first()
    ).toBeVisible();
    await expect(button(member, "automation.new")).toHaveCount(0);
    await expect(member.locator("[data-automation]")).toHaveCount(0);
    await expect(member.locator("body")).not.toContainText(suffix);
    const refused = await member.request.get(rulesPath + "?project=" + project.id);
    expect([403, 404]).toContain(refused.status());
    expect(await refused.text()).not.toContain(suffix);
    const unscoped = await member.request.get(rulesPath);
    expect(unscoped.ok()).toBe(true);
    expect(await unscoped.text()).not.toContain(suffix);
    await screen(member, "automations-member");

    const refusedFlow = await member.request.get(flow);
    expect(refusedFlow.status()).toBe(404);
    expect(await refusedFlow.text()).not.toContain(suffix);

    // A copy has the same steps, starts off and does nothing.
    const openMenu = () =>
      manager.getByRole("button", { name: copy("automation.more").replace("{name}", title), exact: true }).click();
    await openMenu();
    const [copied] = await Promise.all([
      answerTo(manager, flowsPath, "POST"),
      manager.getByRole("menuitem", { name: copy("flow.duplicate"), exact: true }).click(),
    ]);
    expect(copied.status()).toBe(201);
    const other = (await copied.json()) as Flow;
    duplicate = flowsPath + other.id + "/";
    expect(other).toMatchObject({ state: "off", place: { project: project.id } });
    expect(other.name).toContain(title);
    expect(other.graph.nodes.map(({ kind }) => kind)).toEqual(["task_created", "task_comment"]);

    const created = await manager.request.post(itemPath, { headers, data: { name: itemTitle } });
    expect(created.status()).toBe(201);
    const issue = (await created.json()) as { id: string };
    item = itemPath + issue.id + "/";
    const runs = flow + "runs/";
    await expect
      .poll(
        async () => {
          const response = await manager.request.get(runs);
          expect(response.ok()).toBe(true);
          const { results } = (await response.json()) as { results: Run[] };
          return results.filter((run) => run.item?.id === issue.id).map((run) => run.status);
        },
        {
          timeout: 90_000,
          intervals: [500, 1000, 2000, 3000],
          message: "Cedar’s automation worker must finish this automation on the new work item",
        }
      )
      .toEqual(["done"]);
    const comments = await manager.request.get(item + "history/?activity_type=issue-comment");
    expect(comments.status()).toBe(200);
    // The copy was off, so the comment stands there once, and it comes from no person.
    const written = (await comments.json()) as { comment_stripped: string; actor_detail: { display_name: string } }[];
    expect(written.map((each) => [each.comment_stripped.trim(), each.actor_detail.display_name])).toEqual([
      [comment, arabic ? "الأتمتة" : "Automation"],
    ]);

    await manager.goto(library);
    await search.fill(suffix);
    await expect(row).toContainText(copy("flow.outcome.done"));
    await capture("row");
    await row.getByRole("link", { name: title, exact: true }).press("Enter");
    await showRun(manager);
    await expect(
      manager
        .getByRole("status")
        .filter({ hasText: copy("flow.outcome.done") })
        .first()
    ).toBeVisible();
    await capture("run");

    await manager.goto(library);
    await search.fill(suffix);
    const [off] = await Promise.all([answerTo(manager, flow + "state/", "POST"), isOn(title).press("Space")]);
    expect(await off.json()).toMatchObject({ state: "off" });
    await expect(isOn(title)).not.toBeChecked();
    await openMenu();
    await manager.getByRole("menuitem", { name: planeCopy("common", "common.delete"), exact: true }).click();
    const [removed] = await Promise.all([
      answerTo(manager, flow, "DELETE"),
      manager.getByRole("alertdialog").or(manager.getByRole("dialog")).getByRole("button").last().click(),
    ]);
    expect(removed.status()).toBe(204);
    flow = undefined;
    await expect(row).toHaveCount(0);
  } finally {
    // Retain the item only for the duration of this test. Never remove an automation found by name alone.
    try {
      await Promise.all(
        [flow, duplicate]
          .filter((path): path is string => !!path)
          .map(async (path) => {
            expect([204, 404]).toContain((await manager.request.delete(path, { headers })).status());
          })
      );
    } finally {
      if (item) expect((await manager.request.delete(item, { headers })).ok()).toBe(true);
    }
  }
});
