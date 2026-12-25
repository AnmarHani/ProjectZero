// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Page } from "@playwright/test";
import { button, copy, expect, language, password, screen, space, test } from "./helpers.js";

const transfer = "/api/pz/org/owner/transfer/";
const manageAdmins = "org.admins.manage";
const roles = space + "/settings/roles/";

async function identity(page: Page) {
  const response = await page.request.get("/api/pz/me/");
  expect(response.ok()).toBe(true);
  const { id, permissions } = await response.json();
  return {
    id: id as string,
    owner: permissions.organization.includes(manageAdmins) as boolean,
    admin: permissions.organization.includes("org.access.manage") as boolean,
  };
}

async function fixtureTransfer(page: Page, user_id: string) {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const answer = await page.request.post(transfer, {
    headers,
    data: { user_id, confirm: true, reason: "Restore Cedar ownership fixture" },
  });
  expect(answer.ok(), await answer.text()).toBe(true);
}

/** Only the session in the tested language opens the UI. The other seeded Admin can restore the fixture. */
async function signInOther(page: Page, email: string) {
  await page.goto("/");
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[type="email"]').press("Enter");
  await page.locator('input[name="password"]').fill(password);
  await page.locator('form button[type="submit"]').click();
  await expect(page).toHaveURL(/\/cedar\/profile\/[^/]+(\/overview)?\/?$/);
}

test("only the sole owner can transfer ownership or change the Admin grants", async ({ visit }, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(200_000);
  const page = await visit("admin");
  const other = await visit();
  await signInOther(other, `admin-${ar ? "en" : "ar"}@e2e.example.com`);
  const [en, arabic] = ar ? [other, page] : [page, other];
  const initial = await identity(en);
  const alternate = await identity(arabic);
  expect(initial).toMatchObject({ owner: true, admin: true });
  expect(alternate).toMatchObject({ owner: false, admin: true });
  const recipient = ar ? initial : alternate;
  const targetName = ar ? "Admin EN" : "Admin AR";
  const ownerName = ar ? "Admin AR" : "Admin EN";
  const badge = page.getByRole("img", { name: copy("owner.locked"), exact: true });
  const shot = async (name: string) => {
    await screen(page, name);
    await page.screenshot({ path: info.outputPath(name + ".png"), animations: "disabled" });
  };
  try {
    if (ar) await fixtureTransfer(en, alternate.id);
    await page.goto(roles);
    await expect(button(page, "owner.transfer")).toBeVisible();
    await expect(badge).toBeVisible();
    await shot("owner-roles");
    await button(page, "people-and-roles.menu").click();
    const panel = page.getByRole("dialog");
    const grant = (name: string) => panel.getByRole("listitem").filter({ hasText: name });
    await expect(grant(ownerName).getByRole("img", { name: copy("owner.locked") })).toBeVisible();
    await expect(button(panel, "owner.transfer")).toBeVisible();
    await shot("owner-access");
    await button(panel, "people-and-roles.done").click();
    await expect(panel).toBeHidden();
    await button(page, "owner.transfer").click();
    const dialog = page.getByRole("dialog", { name: copy("owner.transfer") });
    const submit = button(dialog, "owner.transfer");
    await expect(submit).toBeDisabled();
    const choose = async (name: string) => {
      await dialog.getByLabel(copy("owner.new_owner")).click();
      await expect(page.getByRole("option").filter({ hasText: ownerName })).toHaveCount(0);
      await page.getByRole("option").filter({ hasText: name }).click();
    };
    await choose("Member " + language().toUpperCase());
    const confirm = dialog.getByRole("checkbox");
    await confirm.click();
    await expect(submit).toBeEnabled();
    await choose(targetName);
    await expect(confirm).not.toBeChecked();
    await expect(submit).toBeDisabled();
    await dialog
      .getByRole("textbox", { name: copy("owner.reason") })
      .fill(ar ? "تسليم مهام الإدارة" : "Administration handover");
    await confirm.click();
    await shot("owner-transfer");
    const [saved] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === transfer && r.request().method() === "POST"),
      submit.click(),
    ]);
    expect(saved.ok(), await saved.text()).toBe(true);
    expect(await saved.json()).toMatchObject({
      owner_id: recipient.id,
      previous_owner_id: ar ? alternate.id : initial.id,
    });
    await expect(dialog).toBeHidden();
    await expect(button(page, "owner.transfer")).toHaveCount(0);
    expect(await identity(page)).toMatchObject({ owner: false, admin: true });
    expect(await identity(other)).toMatchObject({ owner: true, admin: true });
    await button(page, "people-and-roles.menu").click();
    await expect(grant(targetName).getByRole("img", { name: copy("owner.locked") })).toBeVisible();
    await expect(button(panel, "owner.transfer")).toHaveCount(0);
    const remove = copy("people-and-roles.remove_role").split("{")[0].trim();
    await expect(grant(ownerName)).toBeVisible();
    await expect(grant(ownerName).getByRole("button", { name: remove })).toHaveCount(0);
    await button(panel, "people-and-roles.done").click();
    await button(page, "roles.add").click();
    await expect(panel.getByRole("checkbox", { name: copy("roles.permission.org.admins.manage") })).toHaveCount(0);
  } finally {
    if ((await identity(arabic)).owner) await fixtureTransfer(arabic, initial.id);
    expect((await identity(en)).owner).toBe(true);
    expect((await identity(arabic)).owner).toBe(false);
  }
});
