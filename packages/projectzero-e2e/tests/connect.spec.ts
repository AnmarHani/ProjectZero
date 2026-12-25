// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Page } from "@playwright/test";
import { button, copy, expect, language, password, planeCopy, screen, test } from "./helpers.js";

const NAME = "Desk agent";
const RETURN = "http://localhost:51234/callback";
const BACK = `${RETURN}?error=access_denied&state=1`;
const asking = { name: NAME, host: "agent.example.net", home: "agent.example.net", doubt: null, back: BACK };

/** What the server says to the page. Its own checks have their own tests, and no program is called here. */
async function answer(page: Page, status: number, json: object) {
  await page.route("**/api/pz/connect/?**", (route) => route.fulfill({ status, json }));
  await page.goto("/connect?client_id=x&state=1");
}
const refusal = (code: string, details: object = {}) => ({ code, message: `The reason: ${code}`, details });
/** A text with a name in it. Marks that nobody sees keep the name together in a sentence of the other script. */
const naming = (key: string, name = NAME) => copy(key).replace(/\{(name|host|home)\}/, `\u2068${name}\u2069`);

test("the page shows who asks and lets a person decide", async ({ visit }) => {
  const page = await visit("member");
  await page.route(`${RETURN}**`, (route) => route.fulfill({ contentType: "text/html", body: "<p>Back</p>" }));

  await answer(page, 200, asking);
  await expect(page.getByRole("heading", { name: naming("connect.wants", asking.host) })).toBeVisible();
  await expect(page.getByText(naming("connect.calls_itself"))).toBeVisible();
  // Not at once: the click could have been meant for another page.
  await expect(button(page, "connect.allow")).toBeDisabled();
  await expect(button(page, "connect.allow")).toBeInViewport();
  await expect(button(page, "connect.allow")).toBeEnabled();
  const given = page.getByRole("status").filter({ hasText: copy("connect.given.everywhere") });
  await expect(given).toContainText(copy("connect.given.everything"));
  await screen(page, "connect");

  await answer(page, 200, { ...asking, home: null, doubt: "unproven" });
  await expect(page.getByText(copy("connect.doubt.unproven"))).toBeVisible();
  await screen(page, "connect-unproven");

  await answer(page, 200, { ...asking, host: "localhost", doubt: "local" });
  await expect(page.getByRole("heading", { name: copy("connect.wants_local") })).toBeVisible();
  await expect(page.getByText(copy("connect.doubt.local"))).toBeVisible();
  await expect(page.getByText(naming("connect.described_by", asking.home))).toBeVisible();
  await page.emulateMedia({ colorScheme: "dark" });
  await screen(page, "connect-local-dark");
  await page.emulateMedia({ colorScheme: "light" });

  // Everything may be read and nothing changed until the person says so.
  let sent: { areas: Record<string, string>; places: null; expires_at: string } | undefined;
  await page.route("**/api/pz/connect/?**", async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    expect(route.request().headers()["x-csrftoken"]).toBeTruthy();
    sent = route.request().postDataJSON();
    await route.fulfill({ json: { to: `${RETURN}?code=1&state=1` } });
  });
  await button(page, "connect.allow").click();
  await page.waitForURL(`${RETURN}?code=1&state=1`);
  expect(new Set(Object.values(sent!.areas))).toEqual(new Set(["read"]));
  expect(sent!.places).toBeNull();
  const days = (new Date(sent!.expires_at).getTime() - Date.now()) / 86_400_000;
  expect(Math.round(days)).toBe(30);

  await answer(page, 200, asking);
  await page.getByRole("button", { name: planeCopy("common", "cancel"), exact: true }).click();
  await page.waitForURL(BACK);
});

test("the page says why a program cannot be connected, and leads back only when it is safe", async ({ visit }) => {
  const page = await visit("member");
  await page.route(`${RETURN}**`, (route) => route.fulfill({ contentType: "text/html", body: "<p>Back</p>" }));

  await answer(page, 422, refusal("connect_wrong_return", { name: NAME }));
  await expect(page.getByText("The reason: connect_wrong_return")).toBeVisible();
  await expect(page.getByRole("button", { name: naming("connect.back") })).toHaveCount(0);
  await expect(button(page, "teams.join.home")).toBeVisible();
  await screen(page, "connect-refused");

  await answer(page, 403, refusal("connect_off"));
  await expect(page.getByText("The reason: connect_off")).toBeVisible();
  await screen(page, "connect-off");

  await answer(page, 422, refusal("connect_unreadable", { host: asking.host }));
  await expect(page.getByText("The reason: connect_unreadable")).toBeVisible();
  await screen(page, "connect-again");

  await answer(page, 422, refusal("connect_not_safe", { name: NAME, back: BACK }));
  await expect(page.getByText("The reason: connect_not_safe")).toBeVisible();
  await screen(page, "connect-back");
  await page.getByRole("button", { name: naming("connect.back") }).click();
  await page.waitForURL(BACK);
});

test("whoever signs in first comes back to the question", async ({ visit }) => {
  const page = await visit();
  await answer(page, 200, asking);
  const field = page.locator('input[type="email"]');
  await field.fill(`member-${language()}@e2e.example.com`);
  await field.press("Enter");
  await page.locator('input[name="password"]').fill(password);
  await page.locator('form button[type="submit"]').click();
  await expect(page).toHaveURL(/\/connect\/?$/);
  await expect(page.getByRole("heading", { name: naming("connect.wants", asking.host) })).toBeVisible();
});
