// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

const meetings = space + "/meetings/";
const settings = space + "/settings/connected-apps/calendly/";
const personalPath = "/api/pz/meetings/calendly/";
const orgPath = "/api/pz/settings/meetings/";
const at = "2026-01-08T09:00:00Z";
const untrusted = "UNTRUSTED_RESPONSE_239";
const rejection = {
  code: "calendly_check_failed",
  message: untrusted,
  details: { problem: "scope_missing", scopes: untrusted },
};

function selected() {
  return test.info().project.name === (language() === "ar" ? "chromium-phone-ar" : "chromium-desktop");
}

/** Intercept the local integration before visiting either screen. No credentials or external requests. */
async function isolate(page: Page) {
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (
      url.hostname === "calendly.com" ||
      url.hostname.endsWith(".calendly.com") ||
      (url.pathname.startsWith("/api/") && url.pathname.includes("/calendly/"))
    )
      return route.abort();
    return route.continue();
  });
}

test("personal Calendly failures use local guidance, and delayed sync can be refreshed and disconnected", async ({
  visit,
}) => {
  test.skip(!selected());
  test.setTimeout(165000);
  const page = await visit("member");
  await isolate(page);
  let state = "off";
  let reads = 0;
  let rejected = false;
  await page.route("**/api/pz/meetings/calendar/**", (route) => {
    reads++;
    return route.fulfill({ json: { results: [], shared_by: [], shared_with: [] } });
  });
  await page.route("**" + personalPath + "**", (route) => {
    const method = route.request().method();
    if (method === "PUT" && !rejected) {
      rejected = true;
      return route.fulfill({ status: 422, json: rejection });
    }
    if (method === "PUT" || method === "POST") state = "pending";
    if (method === "DELETE") state = "off";
    return route.fulfill({
      json: {
        connected: state !== "off",
        state,
        account: "Cedar Personal",
        problem: state === "failing" ? "unreachable" : null,
        last_ok_at: state === "ok" ? at : null,
        following: state === "ok" ? 1 : 0,
      },
    });
  });
  await page.clock.install();
  await page.goto(meetings);
  await expect(button(page, "calendar.share")).toBeEnabled();
  await button(page, "calendar.sync.connect").click();
  const dialog = page.getByRole("dialog", { name: "Calendly" });
  const field = dialog.locator('input[type="password"]');
  await field.fill("disposable fixture");
  await button(dialog, "calendar.sync.connect").click();
  await expect(dialog).toContainText(copy("meetings.problem.personal_scope"));
  await expect(dialog).not.toContainText(untrusted);
  await button(dialog, "calendar.sync.connect").click();
  await expect(dialog).toContainText(copy("calendar.sync.pending"));
  await expect(field).toHaveValue("");
  await expect(button(dialog, "calendar.sync.now")).toBeDisabled();
  state = "failing";
  await expect(dialog).toContainText(copy("meetings.problem.connection"), { timeout: 15000 });
  await expect(dialog).not.toContainText("unreachable");
  await screen(page, "calendly-personal-failure");
  await button(dialog, "calendar.sync.now").click();
  await expect(dialog).toContainText(copy("calendar.sync.pending"));
  await page.clock.fastForward(91_000);
  await expect(dialog).toContainText(copy("calendar.sync.stalled"));
  const previous = reads;
  state = "ok";
  await button(dialog, "calendar.sync.refresh").click();
  await expect(dialog).toContainText(copy("calendar.sync.ok"), { timeout: 10000 });
  await expect.poll(() => reads).toBeGreaterThan(previous);
  await expect(dialog).not.toContainText(copy("meetings.problem.connection"));
  await button(dialog, "calendar.sync.disconnect").click();
  await expect(dialog).toContainText(copy("calendar.sync.confirm"));
  await button(dialog, "calendar.sync.disconnect").click();
  await expect(dialog).toBeHidden();
  await expect(button(page, "calendar.sync.connect")).toBeVisible();
  await expect(button(page, "calendar.share")).toBeEnabled();
  await page.goto(settings);
  await expect(page.getByText(copy("shell.no_access"), { exact: true })).toBeVisible();
  await expect(page.locator('input[type="password"]')).toHaveCount(0);
});

test("organization Calendly checks, replaces and disconnects a connection and links a project", async ({ visit }) => {
  test.skip(!selected());
  test.setTimeout(165000);
  const page = await visit("admin");
  await isolate(page);
  let connected = false;
  let tries = 0;
  let reading = false;
  let linked = false;
  const project = { id: "demo", label: "Cedar Project" };
  const title = language() === "ar" ? "اجتماع تجريبي" : "Sample meeting";
  const row = () => ({
    name: title,
    owner: "Cedar Team",
    uri: "sample",
    active: true,
    gone: false,
    kind: "solo",
    project: linked ? { ...project, archived: false } : null,
  });
  await page.route("**" + orgPath + "**", (route) => {
    const path = new URL(route.request().url()).pathname.slice(orgPath.length);
    const method = route.request().method();
    if (path === "calendly/event-types/")
      return route.fulfill({ json: { results: [row()], projects: [project], problem: null } });
    if (path === "calendly/links/") {
      linked = route.request().postDataJSON().project === project.id;
      return route.fulfill({ json: row() });
    }
    if (path === "calendly/test/")
      return route.fulfill({ json: { ok: true, account: "Cedar", at, problem: null, explanation: untrusted } });
    if (path === "calendly/read-now/") {
      reading = true;
      return route.fulfill({ status: 204 });
    }
    if (method === "PUT") {
      tries++;
      if (tries === 1) return route.fulfill({ status: 422, json: rejection });
      connected = true;
    }
    if (method === "DELETE") {
      connected = false;
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({
      json: {
        interval_minutes: 15,
        window_days: 14,
        calendly: {
          account: "Cedar",
          connected_at: connected ? at : null,
          state: connected ? "ok" : "off",
          token_set: connected,
          status: reading ? { state: "ok", last_ok_at: at, last_try_at: at } : {},
          following: 0,
        },
      },
    });
  });
  await page.goto(settings);
  const field = page.locator('input[type="password"]');
  await expect(field).toHaveAttribute("autocomplete", "off");
  await expect(field).toHaveAttribute("dir", "ltr");
  await field.fill("disposable fixture");
  await button(page, "meetings.settings.connect").click();
  await expect(page.getByText(copy("meetings.problem.organization_scope"), { exact: true })).toBeVisible();
  await expect(page.locator("body")).not.toContainText(untrusted);
  await field.fill("second fixture");
  await button(page, "meetings.settings.connect").click();
  await expect(field).toHaveValue("");
  await field.fill("replacement fixture");
  await button(page, "meetings.settings.replace").click();
  await expect(field).toHaveValue("");
  expect(tries).toBe(3);
  await button(page, "meetings.settings.test").click();
  await expect(page.getByText(copy("meetings.problem.passed"), { exact: true })).toBeVisible();
  await expect(page.locator("body")).not.toContainText(untrusted);
  await button(page, "meetings.settings.read_now").click();
  await expect.poll(() => reading).toBe(true);
  await expect(button(page, "meetings.settings.read_now")).toBeEnabled();
  const choose = page.getByLabel(copy("meetings.links.choose_for").replace("{type}", title), { exact: true });
  const confirm = page.getByRole("alertdialog");
  await choose.click();
  await page.getByRole("option", { name: project.label }).click();
  await expect(confirm).toContainText(project.label);
  await screen(page, "calendly-organization-link");
  await button(confirm, "meetings.links.link").click();
  await expect(confirm).toBeHidden();
  expect(linked).toBe(true);
  await choose.click();
  await page.getByRole("option", { name: copy("meetings.links.not_linked") }).click();
  await button(confirm, "meetings.links.unlink").click();
  await expect(confirm).toBeHidden();
  expect(linked).toBe(false);
  await button(page, "meetings.settings.disconnect").click();
  await expect(confirm).toContainText(copy("meetings.settings.disconnect_dialog.title"));
  await button(confirm, "meetings.settings.disconnect").click();
  await expect(button(page, "meetings.settings.connect")).toBeVisible();
  expect(connected).toBe(false);
});
