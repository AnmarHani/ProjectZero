// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, space, test } from "./helpers.js";

test("connection tests show realistic plan times, capacity and schema limits", async ({ visit }, info) => {
  const page = await visit("admin");
  const id = randomUUID();
  const at = new Date().toISOString();
  const samples = [
    { band: "fast", plan_seconds: 12, schema_ok: true, slots: 2 },
    { band: "slow", plan_seconds: 184, schema_ok: false, slots: 4 },
    { band: "fast", plan_seconds: 8, schema_ok: true, slots: 1 },
    { band: "fast", plan_seconds: 8, schema_ok: true, slots: 11 },
  ];
  let report: (typeof samples)[number] | undefined;
  await page.route("**/api/pz/ai/connections/", (route) =>
    route.fulfill({
      json: {
        connections: [
          {
            id,
            name: "Test connection",
            model: "Demo",
            provider: "openai_compatible",
            base_url: "http://fake-ai:8001",
            assigned_capabilities: ["chat"],
            playbooks_count: 0,
            last_test_ok: report ? true : null,
            last_test_at: report ? at : null,
            last_test_report: report && { ...report, first_word_seconds: 1, words_per_second: 3 },
          },
        ],
      },
    })
  );
  await page.route(`**/api/pz/ai/connections/${id}/test/`, (route) => {
    report = samples.shift();
    return route.fulfill({
      contentType: "text/event-stream",
      body: "event: done\ndata: " + JSON.stringify(report) + "\n\n",
    });
  });
  await page.goto(space + "/settings/ai/");
  const card = page.getByRole("article").filter({ hasText: "Test connection" });
  const control = button(card, "ai-settings.test.short");
  await control.click();
  await expect(card).toContainText(language() === "ar" ? /12 ثانية/ : "12 seconds");
  await expect(card).toContainText(language() === "ar" ? "يخدم شخصين" : "serves 2 people");
  await expect(card).not.toContainText(copy("ai-settings.test.plan_slow"));
  await control.click();
  await expect(card).toContainText(language() === "ar" ? "3 دقائق" : "3 minutes");
  await expect(card).toContainText(copy("ai-settings.test.plan_slow"));
  await expect(card).toContainText(copy("ai-settings.test.no_schema"));
  await expect(card).toContainText(language() === "ar" ? "يخدم 4 أشخاص" : "serves 4 people");
  await page.screenshot({ path: info.outputPath("ai-plan-time.png") });
  await control.click();
  await expect(card).toContainText(language() === "ar" ? "يخدم شخصًا واحدًا" : "serves 1 person");
  await control.click();
  await expect(card).toContainText(language() === "ar" ? "يخدم 11 شخصًا" : "serves 11 people");
});
