// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Page } from "@playwright/test";
import { button, copy, expect, size } from "./helpers.js";

export type Flow = {
  id: string;
  name: string;
  state: string;
  place: object;
  graph: { nodes: Step[]; edges: object[] };
};
type Step = { id: string; kind: string; params: Record<string, unknown> };
export const flowsPath = "/api/pz/automation/flows/";

export const answerTo = (page: Page, path: string, method: string) =>
  page.waitForResponse(
    (response) => new URL(response.url()).pathname === path && response.request().method() === method
  );

/** Opens an empty automation at the place that the list is about, and returns it. */
export async function startFromNothing(page: Page) {
  // An empty list offers it a second time, below its explanation.
  await button(page, "automation.new").first().press("Enter");
  const window = page.getByRole("dialog");
  const nothing = window.getByRole("button", { name: copy("automation.from_nothing") });
  const [made] = await Promise.all([answerTo(page, flowsPath, "POST"), nothing.press("Enter")]);
  expect(made.status(), await made.text()).toBe(201);
  const flow = (await made.json()) as Flow;
  await expect(page).toHaveURL(new RegExp(`/automations/${flow.id}/?$`));
  await expect(page.getByRole("heading", { name: copy("flow.begin.title"), exact: true })).toBeVisible();
  return flow;
}

const steps = (page: Page) => page.locator("[data-step]");

/** Adds a step after the last one: with "+" on its card, or on a phone with the button below it. Its settings are open. */
export async function addStep(page: Page, kind: string) {
  const before = await steps(page).count();
  if (size(page) === "phone") {
    // The settings of the step before lie over the list.
    if (await button(page, "flow.step.more").count()) await page.keyboard.press("Escape");
    await expect(button(page, "flow.step.more")).toHaveCount(0);
    await page
      .getByRole("button", { name: copy("flow.outline.add"), exact: true })
      .last()
      .click();
  } else {
    const last = page.locator(".react-flow__node").last();
    await last.focus();
    await last.press("+");
  }
  await page.getByRole("dialog").locator(`[data-kind="${kind}"]`).click();
  await expect(steps(page)).toHaveCount(before + 1);
}

export const setting = (page: Page, key: string) => page.locator(`[data-key="${key}"]`);
export async function write(page: Page, key: string, text: string) {
  await setting(page, key).getByRole("textbox").click();
  await page.keyboard.type(text);
}

/** Publishes what is on the screen, which also switches it on, and returns the automation as the server has it. */
export async function publish(page: Page, id: string) {
  const [answer] = await Promise.all([
    answerTo(page, `${flowsPath}${id}/publish/`, "POST"),
    button(page, "flow.publish.do").press("Enter"),
  ]);
  expect(answer.status(), await answer.text()).toBe(200);
  await expect(page.getByRole("switch", { name: copy("flow.state.switch"), exact: true })).toBeChecked();
  return (await answer.json()) as Flow;
}

/** Opens the runs and shows the only one on the steps. */
export async function showRun(page: Page) {
  if (size(page) === "phone") {
    await page.getByRole("button", { name: copy("flow.more"), exact: true }).click();
    await page.getByRole("menuitem", { name: copy("flow.runs.title"), exact: true }).click();
  } else await button(page, "flow.runs.title").press("Enter");
  const runs = page.locator("[data-run]");
  await expect(runs).toHaveCount(1);
  await expect(runs).toContainText(copy("flow.outcome.done"));
  await runs.press("Enter");
  await expect(button(page, "flow.run.back")).toBeVisible();
}
