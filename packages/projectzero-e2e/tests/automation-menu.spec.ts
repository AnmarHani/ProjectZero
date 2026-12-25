// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Locator, Page } from "@playwright/test";
import { addStep, flowsPath, setting, startFromNothing } from "./automation-helpers.js";
import { button, copy, expect, headersFor, screen, space, test } from "./helpers.js";

const cards = (page: Page) => page.locator(".react-flow__node");
const card = (page: Page, text: string) => cards(page).filter({ hasText: text });

/** Opens the menu of something with the right mouse button and chooses from it. */
async function choose(page: Page, target: Locator, label: string, at?: { x: number; y: number }) {
  await target.click({ button: "right", position: at });
  await page.getByRole("menu").getByRole("menuitem", { name: label }).click();
  await expect(page.getByRole("menu")).toHaveCount(0);
}

/** A request type with one question. Returns its address. */
async function publishedType(page: Page, name: string) {
  const headers = await headersFor(page);
  const ask = async (method: string, path: string, data?: object) => {
    const answer = await page.request.fetch(path, { method, headers, data });
    expect(answer.ok(), await answer.text()).toBe(true);
    return answer.json();
  };
  const { results } = await ask("GET", "/api/pz/departments/");
  const { id } = results.find(({ code }: { code: string }) => code === "OPS");
  const icon = { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } };
  const label = { en: name, ar: name };
  const made = await ask("POST", `/api/pz/departments/${id}/request-types/`, { name: label, icon });
  const type = `/api/pz/request-types/${made.id}/`;
  const nothing = { en: "", ar: "" };
  const question = { key: "purpose", field_id: null, type: "text", label: { en: "Purpose", ar: "الغرض" } };
  const questions = [{ ...question, help: nothing, required: false, options: [] }];
  const form = { sections: [{ key: "details", title: label, questions }] };
  await ask("PATCH", type, { draft: { form, chain: { steps: [] } } });
  await ask("POST", `${type}publish/`, { reason: "Browser test" });
  return type;
}

test("steps have a menu of their own, and a call goes on by its status code", async ({ visit }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium-desktop");
  test.setTimeout(120_000);
  const page = await visit("manager");
  await page.goto(`${space}/automations/`);
  const { id } = await startFromNothing(page);
  try {
    await page.locator('[data-kind="manual"]').press("Enter");
    await addStep(page, "http");
    const call = cards(page).last();
    await expect(call.getByRole("listitem")).toHaveText(["Success", "Failed"]);
    await setting(page, "branches")
      .getByRole("button", { name: copy("flow.codes.add") })
      .click();
    await setting(page, "branches").getByRole("textbox").fill("4**");
    await expect(call.getByRole("listitem")).toHaveText(["4**", "Success", "Failed"]);
    await screen(page, "automation-status-codes");

    // The menu of a step.
    await call.click({ button: "right" });
    const menu = page.getByRole("menu", { name: copy("flow.menu.label") });
    await expect(menu.getByRole("menuitem")).toContainText([
      copy("flow.menu.open"),
      copy("flow.test.step"),
      copy("flow.menu.rename"),
      copy("flow.menu.add_after"),
      copy("flow.menu.cut"),
      copy("flow.menu.copy"),
      copy("flow.menu.duplicate"),
      copy("flow.menu.off"),
      "Delete",
    ]);
    await screen(page, "automation-step-menu");
    await menu.getByRole("menuitem", { name: copy("flow.menu.rename") }).click();
    await expect(page.getByRole("textbox", { name: copy("flow.step.name"), exact: true })).toBeFocused();
    await page.keyboard.type("Look at the shop");
    await choose(page, card(page, "Look at the shop"), copy("flow.menu.duplicate"));
    await expect(cards(page)).toHaveCount(3);
    await choose(page, card(page, "Look at the shop").last(), copy("flow.menu.off"));
    await expect(card(page, copy("flow.step.is_off"))).toHaveCount(1);

    // Several steps at once, the empty canvas and a line.
    await page.locator(".pz-flow").press("Control+a");
    await choose(page, cards(page).first(), "Delete 3 steps");
    await expect(cards(page)).toHaveCount(0);
    await page.keyboard.press("Control+z");
    await expect(cards(page)).toHaveCount(3);
    const canvas = page.locator(".react-flow__pane");
    await choose(page, canvas, copy("flow.canvas.tidy"), { x: 20, y: 20 });
    // The "+" stands in the middle of the line and belongs to it.
    await choose(page, page.locator(".react-flow__edgelabel-renderer button").first(), copy("flow.line.remove"));
    await expect(page.locator(".react-flow__edge")).toHaveCount(0);
    await choose(page, canvas, copy("flow.undo"), { x: 20, y: 20 });
    await expect(page.locator(".react-flow__edge")).toHaveCount(1);

    // The same in the list.
    await page.getByRole("button", { name: copy("flow.view.list"), exact: true }).click();
    await choose(page, page.locator("[data-row]").last(), "Delete");
    await expect(page.locator("[data-row]")).toHaveCount(2);
  } finally {
    await page.request.delete(`${flowsPath}${id}/`, { headers: await headersFor(page) });
  }
});

test("an automation answers the questions of a request type", async ({ visit }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium-desktop");
  // The manager of the department may send its requests. Nobody is offered a type that they may not send.
  const page = await visit("department");
  const name = `Equipment ${randomUUID().slice(0, 8)}`;
  const type = await publishedType(page, name);
  await page.goto(`${space}/automations/`);
  const { id } = await startFromNothing(page);
  try {
    await page.locator('[data-kind="manual"]').press("Enter");
    await addStep(page, "request_create");
    await setting(page, "type").getByRole("button").click();
    await page.getByRole("option", { name }).click();
    await expect(setting(page, "answers").getByRole("textbox").first()).toBeVisible();
    await screen(page, "automation-send-request");
    await expect(button(page, "flow.publish.do")).toBeEnabled();
  } finally {
    await page.request.delete(`${flowsPath}${id}/`, { headers: await headersFor(page) });
    await page.request.post(`${type}retire/`, { headers: await headersFor(page), data: {} });
  }
});
