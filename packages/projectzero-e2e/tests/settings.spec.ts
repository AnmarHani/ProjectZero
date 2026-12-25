// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Locator, Page } from "@playwright/test";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

const settings = space + "/settings/";
const field = (scope: Page | Locator, key: string) => scope.getByLabel(copy(key), { exact: true });

async function save(page: Page, path: string, control: Locator) {
  const saved = page.waitForResponse(
    (response) => response.url().endsWith("/api/pz/" + path) && ["POST", "PUT"].includes(response.request().method())
  );
  await control.click();
  const response = await saved;
  expect(response.ok(), `${path} returned ${response.status()}`).toBe(true);
  return response;
}

async function createUnit(page: Page, kind: "departments" | "teams", name: string, code: string) {
  await page.getByRole("tab", { name: copy(`units.${kind}.title`) }).click();
  await button(page, `units.${kind}.add`).click();
  const dialog = page.getByRole("dialog").last();
  await field(dialog, "common.name.en").fill(name);
  if (kind === "departments") await field(dialog, "units.code").fill(code);
  await screen(page, "add-" + kind);
  const created = await save(page, kind + "/", dialog.locator('button[type="submit"]'));
  if (kind === "departments") {
    const { id } = (await created.json()) as { id: string };
    await expect(page).toHaveURL(new RegExp(`/departments/${id}/?$`));
  }
  await expect(page.getByText(name, { exact: true }).filter({ visible: true }).first()).toBeVisible();
  if (kind === "teams") await expect(page.getByText(copy("units.nobody"), { exact: true })).toBeVisible();
  if (kind === "teams" && size(page) === "phone") {
    // Selecting the new team opens its detail sheet over the directory tabs.
    const sheet = page.getByRole("dialog", { name, exact: true });
    await expect(sheet.getByRole("heading", { name, exact: true })).toBeVisible();
    await screen(page, kind);
    await page.keyboard.press("Escape");
    await expect(sheet).toBeHidden();
    return;
  }
  await screen(page, kind);
}

test("save organization settings, explain access and check the audit log", async ({ visit }) => {
  const page = await visit("admin");
  const code = "C" + Date.now().toString(36).slice(-5).toUpperCase();
  const product = "Cedar " + code;
  const department = "Planning " + code;
  const role = "Reviewer " + code;
  const person = "Member " + language().toUpperCase();
  const dialog = page.getByRole("dialog").last();

  await page.goto(settings);
  const brand = field(page, "branding.product_name");
  await brand.fill(product);
  await save(page, "settings/branding/", page.locator("form").filter({ has: brand }).locator('button[type="submit"]'));
  await screen(page, "branding");
  const guest = await visit();
  await guest.goto("/");
  await expect(guest.getByText(product, { exact: false }).first()).toBeVisible();
  await screen(guest, "branded-sign-in");

  await page.goto(settings + "departments/");
  await createUnit(page, "teams", "Planning team " + code, code);
  await createUnit(page, "departments", department, code);
  await page.goto(settings + "roles/");
  await button(page, "roles.add").click();
  await field(dialog, "common.name.en").fill(role);
  await dialog.getByRole("checkbox", { name: copy("roles.permission.project.read"), exact: true }).click();
  await screen(page, "new-role");
  await save(page, "roles/", button(dialog, "roles.save"));
  await expect(page.getByText(role, { exact: true })).toBeVisible();
  await screen(page, "roles");

  await page.goto(settings + "departments/");
  await page.getByRole("link", { name: department }).click();
  const grants = page.getByRole("region", { name: copy("access.grants.roles") });
  const who = grants.getByPlaceholder(copy("access.type_a_name"));
  await who.fill(person);
  await page.getByRole("option").filter({ hasText: person }).click();
  if ((await who.getAttribute("aria-expanded")) === "true") await who.press("Escape");
  const reader = language() === "ar" ? "قارئ" : "Reader";
  await grants.getByRole("button", { name: `${copy("access.grants.choose_role")}, ${reader}`, exact: true }).click();
  // Previous runs can push the new reviewer past the rendered part of this virtualized list.
  const options = page.getByRole("listbox", { name: copy("access.grants.choose_role") });
  await expect(options).toBeVisible();
  const reviewer = options.getByRole("option").filter({ hasText: role });
  await expect
    .poll(async () => {
      if (await reviewer.count()) return true;
      await options.getByRole("option").last().scrollIntoViewIfNeeded();
      return false;
    })
    .toBe(true);
  await reviewer.click();
  await save(page, "grants/", button(grants, "people-and-roles.add.button"));
  const grant = grants.getByRole("listitem").filter({ hasText: person }).filter({ hasText: role });
  await expect(grant).toBeVisible();
  await screen(page, "department-access");
  await button(grant, "access.why.ask").click();
  const why = page.getByRole("dialog", { name: copy("access.why.title").replace("{name}", person) });
  await expect(why).toContainText(copy("access.why.by_name"));
  await expect(why).toContainText(role);
  await screen(page, "why-access");
  await page.keyboard.press("Escape");

  await page.goto(settings + "email/");
  await field(page, "email.host").fill(`mail-${code.toLowerCase()}.invalid`);
  await field(page, "email.port").fill("2525");
  await field(page, "email.from_address").fill("sender@e2e.example.com");
  await save(page, "settings/email/", page.locator('form button[type="submit"]').first());
  try {
    await screen(page, "email");
  } finally {
    // With a relay enabled the next invitation would expect a code from the nonexistent mail server.
    await field(page, "email.host").clear();
    await save(page, "settings/email/", page.locator('form button[type="submit"]').first());
  }

  await page.goto(settings + "sign-in/");
  const client = field(page, "signin.google.client_id");
  await client.fill("disabled-" + code);
  await save(
    page,
    "settings/sign-in/google/",
    page.locator("form").filter({ has: client }).locator('button[type="submit"]')
  );
  await screen(page, "sign-in-settings");

  await page.goto(settings + "ai/");
  await button(page, "ai-settings.connections.add").first().click();
  await field(dialog, "ai-settings.dialog.name").fill("Fixture " + code);
  await field(dialog, "ai-settings.dialog.base_url").fill("http://fake-ai:8001");
  await field(dialog, "ai-settings.dialog.model").fill("plain");
  await screen(page, "ai-connection");
  await save(page, "ai/connections/", button(dialog, "ai-settings.dialog.save"));
  await expect(page.getByText("Fixture " + code, { exact: true })).toBeVisible();
  await screen(page, "ai-settings");

  await page.goto(settings + "audit-log/");
  const audit = page.getByRole("table");
  const entries = [
    role,
    department,
    "Planning team " + code,
    /added an AI connection|إضافة اتصال ذكاء اصطناعي/,
    /gave the role|منح الدور/,
    /changed the name and look|تغيير الاسم والمظهر/,
    /changed the email settings|تغيير إعدادات البريد/,
    /changed the sign-in settings|تغيير إعدادات تسجيل الدخول/,
  ];
  await Promise.all(entries.map((entry) => expect(audit).toContainText(entry)));
  await screen(page, "audit");
  await page.goto(settings + "jobs/");
  await expect(page.getByText(copy("jobs.failed"), { exact: true })).toBeVisible();
  await expect(page.getByText(copy("jobs.backups.last"), { exact: true })).toBeVisible();
  await expect(page.getByText(copy("jobs.none"), { exact: true })).toBeVisible();
  await screen(page, "jobs");
});
