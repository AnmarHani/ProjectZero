// SPDX-License-Identifier: AGPL-3.0-only

import { copy, expect, language, password, test } from "./helpers.js";

test("the sign-in form says when it cannot ask the server, and works again afterwards", async ({ visit }, info) => {
  test.skip(info.project.name !== (language() === "ar" ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit();
  const token = "**/auth/get-csrf-token/";
  await page.route(token, (route) => route.fulfill({ status: 429, json: {} }));
  await page.goto("/");
  await page.locator('input[type="email"]').fill(`member-${language()}@e2e.example.com`);
  await page.locator('input[type="email"]').press("Enter");
  await page.locator('input[name="password"]').fill(password);
  const go = page.locator('form button[type="submit"]');
  await go.click();
  await expect(page.getByText(copy("signin-errors.busy_network"))).toBeVisible();

  await page.unroute(token);
  await page.route(token, (route) => route.abort());
  await go.click();
  await expect(page.getByText(copy("signin-errors.unreachable"))).toBeVisible();

  await page.unroute(token);
  await go.click();
  await expect(page).toHaveURL(/\/cedar\//);
});

test("the app waits while too many of one network ask, and opens by itself", async ({ visit }, info) => {
  test.skip(info.project.name !== "chromium-desktop");
  const page = await visit();
  let asked = 0;
  await page.route("**/api/instances/", (route) => {
    asked += 1;
    return asked === 1 ? route.fulfill({ status: 429, json: {} }) : route.continue();
  });
  await page.goto("/");
  await expect.poll(() => asked).toBe(1);
  await expect(page.getByRole("heading")).toHaveCount(0);
  await expect(page.locator('input[type="email"]')).toBeVisible({ timeout: 15_000 });
});
