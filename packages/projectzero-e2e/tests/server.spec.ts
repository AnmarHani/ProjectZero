import type { Page } from "@playwright/test";
import { button, copy, expect, screen, space, test } from "./helpers.js";

const SERVER = "**/api/pz/settings/server/";
const RELEASES = SERVER + "releases/";
const UPDATE = SERVER + "update/";

const ID = "5f7c1f9e-0000-4000-8000-000000000000";
const update = (more: object) => {
  const usual = { id: ID, version: "1.1.0", from: "1.0.0", state: "running", step: "check", message: "" };
  return { ...usual, at: new Date().toISOString(), ...more };
};

/** The page with a made up server behind it. What `server` says can be changed on the way. */
async function open(page: Page, more: object = {}) {
  const server = {
    version: "1.0.0",
    state: "newer",
    latest: { version: "1.1.0", notes_url: "https://example.com/notes", next: "1.1.0", is_major: false },
    check: { automatic: false, checked_at: new Date().toISOString(), problem: null as string | null },
    updater: "here",
    update: null as object | null,
    https: {
      way: "auto",
      domain: "desk.example.com",
      is_on: true,
      certificate: { issuer: "Harbour Certificates", expires_at: new Date(Date.now() + 5 * 864e5).toISOString() },
    },
    backups: { last_backup: null, last_restore_test: null, target_set: false, encrypted: false, warning: "stale" },
    memory: { total: 8 * 1024 ** 3, available: 3 * 1024 ** 3 },
    disk: { total: 100 * 1024 ** 3, free: 5 * 1024 ** 3 },
    services: { database: true, cache: true, broker: true, storage: false },
    ...more,
  };
  await page.route(SERVER, (route) => route.fulfill({ json: server }));
  await page.goto(`${space}/settings/server/`);
  return server;
}

const says = (page: Page, key: string, values: Record<string, string> = {}) =>
  page.getByText(
    Object.entries(values).reduce((text, [name, value]) => text.replace(`{${name}}`, value), copy(key)),
    { exact: true }
  );

test("the page of a server that nobody has checked asks nobody by itself", async ({ visit }) => {
  const page = await visit("admin");
  await page.goto(`${space}/settings/server/`);
  await expect(page.getByRole("heading", { name: copy("server.address.title") })).toBeVisible();
  const daily = page.getByRole("switch", { name: copy("server.daily.title") });
  await expect(daily).not.toBeChecked();
  await daily.click();
  await expect(daily).toBeChecked();
  await page.reload();
  await expect(daily).toBeChecked();
  await daily.click();
  await expect(daily).not.toBeChecked();
  await screen(page, "server");
});

test("a check that finds a newer version offers it", async ({ visit }) => {
  const page = await visit("admin");
  const server = await open(page, { state: "unchecked", latest: null });
  await expect(says(page, "server.version.unchecked")).toBeVisible();
  const latest = { version: "1.1.0", notes_url: "https://example.com/notes", next: "1.1.0", is_major: false };
  await page.route(RELEASES, (route) =>
    route.fulfill({ json: { version: "1.0.0", state: "newer", latest, check: server.check } })
  );
  await button(page, "server.version.check_now").click();
  await expect(says(page, "server.version.newer", { version: "1.1.0" })).toBeVisible();
  await expect(page.getByRole("link", { name: copy("server.version.notes") })).toHaveAttribute(
    "href",
    latest.notes_url
  );
  await expect(says(page, "server.address.expires_soon")).toBeVisible();
  await screen(page, "server-newer");
});

test("without the updater the page shows the command", async ({ visit }) => {
  const page = await visit("admin");
  await open(page, { updater: "none" });
  await expect(page.getByText("./projectzero update", { exact: true })).toBeVisible();
  await expect(page.getByText("./projectzero domain", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /1\.1\.0/ })).toHaveCount(0);
});

test("an update is confirmed, goes on while the server is away, and ends", async ({ visit }) => {
  const page = await visit("admin");
  const server = await open(page);
  let now: object | null = update({ state: "waiting", step: null });
  const asked: unknown[] = [];
  await page.route(UPDATE, (route) => {
    if (route.request().method() === "POST") asked.push(route.request().postDataJSON());
    return now
      ? route.fulfill({ json: { version: "1.0.0", updater: "here", update: now } })
      : route.fulfill({ status: 502, body: "" });
  });

  await page.getByRole("button", { name: /1\.1\.0/ }).click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog).toContainText(copy("server.confirm.about"));
  expect(asked).toEqual([]);
  await button(dialog, "server.confirm.start").click();
  await expect(says(page, "server.progress.waiting")).toBeVisible();
  expect(asked).toEqual([{ version: "1.1.0" }]);

  const step = page.locator('[aria-current="step"]');
  now = update({ step: "backup" });
  await expect(step).toContainText(copy("server.steps.backup"));
  await screen(page, "server-update");
  now = null;
  await expect(says(page, "server.progress.away")).toBeVisible();
  await expect(step).toContainText(copy("server.steps.backup"));
  now = update({ step: "health" });
  await expect(step).toContainText(copy("server.steps.health"));

  now = update({ state: "done", step: "health" });
  Object.assign(server, { version: "1.1.0", state: "current", update: now });
  await expect(says(page, "server.end.done", { version: "1.1.0" })).toBeVisible();
  await expect(button(page, "server.end.reload")).toBeVisible();
  await expect(says(page, "server.version.current")).toBeVisible();
});

test("a page that is opened during an update shows it, also when it goes back", async ({ visit }) => {
  const page = await visit("admin");
  let now = update({ step: "start" });
  await page.route(UPDATE, (route) => route.fulfill({ json: { version: "1.0.0", updater: "here", update: now } }));
  const server = await open(page, { update: now });
  await expect(page.locator('[aria-current="step"]')).toContainText(copy("server.steps.start"));
  now = update({ step: "rollback" });
  await expect(says(page, "server.progress.goes_back")).toBeVisible();
  now = update({ state: "rolled_back", step: "rollback", message: "The app did not answer" });
  server.update = now;
  await expect(says(page, "server.end.rolled_back", { version: "1.1.0", from: "1.0.0" })).toBeVisible();
  await expect(page.getByText(/The app did not answer/)).toBeVisible();
  // It can be tried again.
  await expect(page.getByRole("button", { name: /1\.1\.0/ })).toBeVisible();
});
