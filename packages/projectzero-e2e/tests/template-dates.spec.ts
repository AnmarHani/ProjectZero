/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

const key = "templates.editor.date_rule.";
const calendar = "/api/pz/settings/working-days/";

test("date pickers round-trip, preserve longer rules and point out the invalid words", async ({ visit }) => {
  const page = await visit("manager");
  test.skip(size(page) === "phone", "The template editor is read-only at phone width.");
  const ar = language() === "ar";
  const suffix = randomUUID().slice(0, 6);
  const name = { en: "Start week " + suffix, ar: "أسبوع البداية " + suffix };
  const first = { en: "First day", ar: "اليوم الأول" };
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const created = await page.request.post("/api/pz/templates/", { headers, data: { kind: "work_item", name } });
  expect(created.status(), await created.text()).toBe(201);
  const template = await created.json();
  const url = "/api/pz/templates/" + template.id + "/";
  try {
    const patch = await page.request.patch(url, {
      headers,
      data: {
        draft_rev: template.draft_rev,
        draft: {
          ...template.draft,
          variables: [{ key: "first_day", type: "date", name: first }],
          items: [{ n: 1, title: name[language()] }],
        },
      },
    });
    expect(patch.ok(), await patch.text()).toBe(true);
    await page.goto(space + "/templates/" + template.id + "/");
    const row = page.locator("#pz-item-1");
    await button(row, "templates.editor.properties.dates").click();
    const field = row.locator("fieldset").first();
    await button(field, key + "fixed").click();
    await expect(button(field, key + "fixed")).toHaveAttribute("aria-pressed", "true");
    await button(field, key + "calculate").click();
    const rule = field.locator('input[dir="ltr"]').last();
    await expect(rule).toHaveValue("START");
    await field.getByLabel(copy(key + "count"), { exact: true }).fill(ar ? "٥" : "5");
    const pick = async (position: number, label: string) => {
      await field.getByRole("combobox").nth(position).click();
      await page.getByRole("option", { name: label, exact: true }).click();
    };
    await pick(0, ar ? "أيام عمل" : "working days");
    await pick(1, copy(key + "before"));
    await pick(2, first[language()]);
    await expect(rule).toHaveValue("{{first_day}} - 5 working days");
    await expect(field.locator('[aria-live="polite"]')).toContainText(first[language()]);
    await expect(rule).toHaveCSS("direction", "ltr");
    await screen(page, "template-rule");
    await rule.fill("{{missing}} + 1 week");
    await expect(rule).toHaveAttribute("aria-invalid", "true");
    await expect(field.locator("bdi .decoration-wavy")).toContainText("missing");
    const complex = "{{first_day}} + 1 month + 1 month";
    await rule.fill(complex);
    await expect(rule).toHaveValue(complex);
    await expect(field.getByRole("combobox")).toHaveCount(0);
    await expect.poll(async () => (await (await page.request.get(url)).json()).draft.items[0]?.start).toBe(complex);
    await page.reload();
    await row.getByRole("button", { name: copy("templates.editor.properties.dates") }).click();
    await expect(rule).toHaveValue(complex);
    await expect(rule).toHaveAttribute("aria-invalid", "false");
  } finally {
    await page.request.delete(url, { headers });
  }
});

test("the working week affects calculations and only an administrator can change it", async ({ visit }) => {
  const page = await visit("admin");
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const { working_days, week_starts, holidays } = await (await page.request.get(calendar)).json();
  const before = { working_days, week_starts, holidays };
  const result = async () => {
    const response = await page.request.post("/api/pz/templates/rules/check/", {
      headers,
      data: { rule: "START + 5 working days", sample: { start: "2027-01-11" } },
    });
    expect(response.ok(), await response.text()).toBe(true);
    return (await response.json()).result;
  };
  const original = await result();
  expect(original).toBeTruthy();
  await page.goto(space + "/settings/");
  const form = page.getByRole("form", { name: copy("working-days.title") });
  const days = form.getByRole("checkbox");
  await expect(days).toHaveCount(7);
  try {
    const active = days.and(form.locator('[aria-checked="true"], :checked'));
    await active.first().click();
    const updated = page.waitForResponse((r) => r.url().endsWith(calendar) && r.request().method() === "PUT");
    await form.locator('button[type="submit"]').click();
    expect((await updated).ok()).toBe(true);
    expect(await result()).not.toBe(original);
    const person = await visit("member");
    await person.goto(space + "/settings/");
    const member = person.getByRole("form", { name: copy("working-days.title") });
    await expect(member.getByRole("checkbox").first()).toBeDisabled();
    await expect(member.locator('button[type="submit"]')).toHaveCount(0);
  } finally {
    expect((await page.request.put(calendar, { headers, data: before })).ok()).toBe(true);
  }
});
