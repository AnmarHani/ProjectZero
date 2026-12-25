// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { AxeBuilder } from "@axe-core/playwright";
import { expect, test as base } from "@playwright/test";
import type { BrowserContext, Locator, Page, Request } from "@playwright/test";
import { rewordCatalogue } from "../../i18n/src/projectzero/words";

export { expect };

export const password = "Sample-Cedar-074!";
export const space = "/cedar";
type Actor = "admin" | "department" | "manager" | "member" | "viewer";
type Visit = (actor?: Actor) => Promise<Page>;
type Catalogue = { [key: string]: Catalogue | string };

const fromRoot = (file: string) => new URL("../../../" + file, import.meta.url);
const promotions = JSON.parse(readFileSync(fromRoot("scripts/projectzero/promotions_rules.json"), "utf8")) as {
  words: string[];
};
// The source uses Python scoped case flags. Keep the case-sensitive plan names separate.
const words = promotions.words.map((source) =>
  source.startsWith("(?i:") && source.endsWith(")") ? new RegExp(source.slice(4, -1), "i") : new RegExp(source)
);

export function language() {
  return base.info().project.use.locale === "ar" ? "ar" : "en";
}

export function copy(key: string) {
  const [name, ...pieces] = key.split(".");
  const file = fromRoot(`apps/web/projectzero/i18n/${language()}/${name}.json`);
  let entry: Catalogue | string = JSON.parse(readFileSync(file, "utf8"));
  for (const piece of pieces) {
    if (typeof entry === "string" || !(piece in entry)) throw new Error("Unknown label " + key);
    entry = entry[piece];
  }
  if (typeof entry !== "string") throw new Error("Missing label " + key);
  return entry;
}

/** A label of Plane's own catalogue, in the words that the app shows it with. */
export function planeCopy(file: string, key: string): string {
  const catalogue: Catalogue = JSON.parse(
    readFileSync(fromRoot(`packages/i18n/src/locales/${language()}/${file}.json`), "utf8")
  );
  const value = key
    .split(".")
    .reduce<Catalogue | string>(
      (entry, part) => (entry as Catalogue)[part],
      rewordCatalogue(language(), file, catalogue)
    );
  if (typeof value !== "string") throw new Error(`Missing label ${key}`);
  return value;
}

/** The button for a new work item above a project's list. On a phone it has the short name. */
export function newWorkItem(page: Page) {
  const short = /one \{([^}]+)\}/.exec(planeCopy("work-item", "issue.label"))![1];
  const name = size(page) === "phone" ? short : planeCopy("work-item", "issue.add.label");
  // The sidebar has a button of the same name.
  return page.getByRole("button", { name, exact: true }).and(page.locator('[data-variant="primary"]'));
}

/** A day or a time as the app writes it. Browsers put different spaces around the dash. */
export const written = (text: string) =>
  new RegExp(text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s*"));

/** What a write outside the screen needs, which the app sends by itself. */
export async function headersFor(page: Page) {
  const answer = await page.request.get("/auth/get-csrf-token/");
  expect(answer.ok()).toBe(true);
  const { csrf_token } = (await answer.json()) as { csrf_token: string };
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
}

export function button(scope: Page | Locator, key: string) {
  return scope.getByRole("button", { name: copy(key), exact: true });
}

export function size(page: Page) {
  return page.viewportSize()!.width === 390 ? "phone" : "desktop";
}

export async function screen(page: Page, name: string) {
  await base.step("Check " + name, async () => {
    const arabic = language() === "ar";
    await expect(page.locator("html")).toHaveAttribute("lang", language());
    if (arabic) await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    // Sample the settled colors, especially when a button has just become enabled.
    await page.evaluate(async () => {
      await document.fonts.ready;
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      // What fades in has too little contrast on the way. A spinner never ends, so it is not waited for.
      const ending = document
        .getAnimations()
        .filter((item) => Number.isFinite(item.effect?.getComputedTiming().endTime));
      await Promise.allSettled(ending.map((item) => item.finished));
    });
    const visible = await page.locator("body").innerText();
    for (const word of words) expect(visible, "Promotion on " + name).not.toMatch(word);
    if (arabic) {
      await page.screenshot({
        path: fileURLToPath(new URL(`../screenshots/ar/${name}-${size(page)}.png`, import.meta.url)),
        animations: "disabled",
        fullPage: true,
      });
    }
    // Beside an open popover the component library puts empty stops that hand the focus on at once.
    const { violations } = await new AxeBuilder({ page }).exclude("[data-base-ui-focus-guard]").analyze();
    const serious = violations
      .filter(({ impact }) => impact === "serious" || impact === "critical")
      .flatMap(({ id, nodes }) =>
        nodes.map(({ target, html, failureSummary }) => ({ id, target, html: html.slice(0, 130), failureSummary }))
      );
    expect.soft(serious, "Accessibility on " + name).toEqual([]);
  });
}

export async function submitPassword(page: Page, email: string, name?: string) {
  const field = page.locator('input[type="email"]');
  await expect(field).toBeVisible();
  if (await field.isEditable()) {
    await field.fill(email);
    await field.press("Enter");
  }
  const secret = page.locator('input[name="password"]');
  await expect(secret).toBeVisible();
  if (name) {
    await page.locator('input[name="name"]').fill(name);
    await page.locator('input[name="confirm_password"]').fill(password);
  }
  await secret.fill(password);
  await screen(page, name ? "register" : "password");
  await page.locator('form button[type="submit"]').click();
  if (name) {
    // Somebody new is shown around first. The settings scenario gives the product another name.
    const welcome = new RegExp(`^${copy("welcome.title").replace("{product}", ".+")}$`);
    await expect(page.getByRole("heading", { name: welcome })).toBeVisible();
    await screen(page, "welcome");
    await button(page, "welcome.skip_all").click();
  }
  await expect(page).toHaveURL(/\/cedar\/profile\/[^/]+(\/overview)?\/?$/);
  await expect(page.getByText(copy("your-work.assigned.empty"), { exact: true })).toBeVisible();
  await screen(page, name ? "your-work" : "overview");
}

/** Remembers what a page asked for, to say after a failure what it was still waiting for. */
function listen(page: Page, refused: string[]) {
  const asked = new Map<Request, { at: number; took?: number; answer?: string }>();
  const said: string[] = [];
  const over = (answer: string) => (request: Request) => {
    const entry = asked.get(request);
    if (entry) Object.assign(entry, { took: Date.now() - entry.at, answer });
  };
  page.on("request", (request) => asked.set(request, { at: Date.now() }));
  // Read at once: a page that closes meanwhile has no answer left to ask for.
  page.on("response", (response) => over(String(response.status()))(response.request()));
  page.on("requestfailed", (request) => over(request.failure()?.errorText ?? "failed")(request));
  page.on("pageerror", (error) => said.push(`page error: ${error.message}`));
  page.on("console", (line) => {
    if (line.type() !== "error") return;
    said.push(`console: ${line.text()}`);
    if (line.text().includes("Content Security Policy")) refused.push(line.text());
  });
  return () => [
    ...[...asked]
      .filter(([, { took, answer }]) => took === undefined || took > 3000 || Number(answer) >= 400)
      .slice(-12)
      .map(([request, { at, took, answer }]) => {
        const time = took === undefined ? `no answer for ${Date.now() - at} ms` : `${answer} after ${took} ms`;
        return `${request.method()} ${new URL(request.url()).pathname}: ${time}`;
      }),
    ...said.slice(-6),
  ];
}

async function tell(title: string, page: Page, lines: string[]) {
  const text = await page
    .locator("body")
    .innerText({ timeout: 2000 })
    .catch(() => "(no text)");
  const shown = text.replace(/\s+/g, " ").slice(0, 300);
  console.log([`SEEN in "${title}" at ${page.url()}: ${shown}`, ...lines].join("\nSEEN   "));
}

export const test = base.extend<{ visit: Visit }>({
  visit: async ({ browser, baseURL, request, viewport }, use) => {
    const response = await request.get("/");
    expect(response.headers()["x-projectzero-test"], "Use the disposable browser stack").toBe("disposable");
    const contexts: BrowserContext[] = [];
    const seen: { page: Page; told: () => string[] }[] = [];
    const refused: string[] = [];
    try {
      await use(async (actor) => {
        const context = await browser.newContext({ baseURL });
        contexts.push(context);
        await context.addInitScript((locale) => localStorage.setItem("userLanguage", locale), language());
        const page = await context.newPage();
        seen.push({ page, told: listen(page, refused) });
        expect(page.viewportSize()).toEqual(viewport);
        if (actor) {
          await page.goto("/");
          await expect(page.locator('input[type="email"]')).toBeVisible();
          await screen(page, "sign-in");
          await submitPassword(page, `${actor}-${language()}@e2e.example.com`);
        }
        return page;
      });
    } finally {
      const { status, expectedStatus, title } = base.info();
      if (status !== expectedStatus) await Promise.all(seen.map(({ page, told }) => tell(title, page, told())));
      await Promise.all(contexts.map((context) => context.close()));
    }
    expect(refused, "The policy of the proxy refused something these pages need").toEqual([]);
  },
});

export async function pickAudience(page: Page, name: string, index = 0) {
  const input = page.getByPlaceholder(copy("access.type_a_name")).nth(index);
  await input.fill(name);
  await page.getByRole("option").filter({ hasText: name }).click();
  if ((await input.getAttribute("aria-expanded")) === "true") await input.press("Escape");
}

export async function peopleMenu(page: Page, name: string, key: string) {
  await page.goto(space + "/settings/members/");
  await page.getByRole("button", { name: copy("units.more").replace("{name}", name) }).click();
  await page.getByRole("menuitem", { name: copy(key) }).click();
}

/** Choose an option in one of our drop-downs. `name` is a part of the text of the option. */
export async function choose(page: Page, box: Locator, name: string) {
  await box.click();
  await page.getByRole("option").filter({ hasText: name }).first().click();
}

/** Opens the window that writes a new dashboard from a description, from the list of dashboards. */
export async function describeDashboard(page: Page) {
  // An empty list offers it a second time, below its explanation.
  await button(page, "dashboards.new").first().press("Enter");
  const start = page.getByRole("dialog", { name: copy("dashboards.start.title"), exact: true });
  await button(start, "dashboards.ai.describe").press("Enter");
}

/** Opens "Add widget" with one of the ready questions, and returns the editor that is filled in by it. */
export async function askQuestion(page: Page, key: string) {
  const question = copy(`dashboards.presets.${key}.question`);
  await button(page, "dashboards.editor.add_widget").click();
  const editor = page.getByRole("dialog", { name: copy("dashboards.editor.add_widget"), exact: true });
  await button(editor, "dashboards.presets.examples").click();
  await editor.getByRole("searchbox", { name: copy("dashboards.presets.search") }).fill(question);
  const example = editor.getByRole("button", { name: question, exact: true });
  await expect(example).toHaveAttribute("title", copy(`dashboards.presets.${key}.scope`));
  await example.press("Enter");
  return editor;
}

/** What the open widget editor counts, such as tasks or approval steps. */
export function widgetSource(editor: Locator, source: string) {
  const [kind, name] = [copy("dashboards.editor.source"), copy("dashboards.editor.sources." + source)];
  return editor.getByLabel(`${kind}, ${name}`, { exact: true });
}

/** What a request beside the page needs to change something, as the person who is signed in there. */
export async function writing(page: Page) {
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
}

/** Chooses a day of the shown month or the next one in one of our date fields. */
export async function pickDay(page: Page, field: Locator, day: string) {
  await field.click();
  const days = page.locator("td[data-day]:not([data-hidden])");
  await expect(days.first()).toBeVisible();
  const wanted = page.locator(`td[data-day="${day}"]:not([data-outside]) button`);
  if (!(await wanted.isVisible())) await days.locator('button[tabindex="0"]').press("PageDown");
  await wanted.click();
  await expect(days).toHaveCount(0);
}

/** Shows the work items of a project as a list, a board, a table or a calendar. The app keeps that for the person. */
export async function switchLayout(page: Page, layout: "list" | "kanban" | "spreadsheet" | "calendar") {
  const label = planeCopy("common", "common.layout");
  if (size(page) === "phone") {
    const content = {
      list: '[class~="group/list-block"]',
      kanban: '[class~="group/kanban-block"]',
      spreadsheet: "table tr",
      calendar: "div.group.relative.h-full",
    };
    await expect(async () => {
      await page.getByRole("button", { name: label, exact: true }).click();
      await page
        .getByRole("menuitem", { name: planeCopy("work-item", `issue.layouts.${layout}`), exact: true })
        .click();
      // Avoid reopening the layout picker while the initial month request is still in flight.
      await expect(page.locator(content[layout]).filter({ visible: true }).first()).toBeVisible({ timeout: 12_000 });
    }).toPass({ timeout: 32_000 });
  } else {
    const tab = page
      .getByRole("tablist", { name: label, exact: true })
      .getByRole("tab", { name: planeCopy("work-item", `issue.layouts.title.${layout}`), exact: true });
    await expect(async () => {
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true", { timeout: 2000 });
    }).toPass({ timeout: 32_000 });
  }
}

/** The panel of the assistant. Its button stands in the bar at the top on a phone, and in the bottom corner elsewhere. */
export async function openAssistant(page: Page) {
  const panel = page.getByRole("complementary", { name: copy("assistant.title"), exact: true });
  const opener = page.locator("[data-assistant-button], [data-assistant-in-bar]").getByRole("button");
  if (!(await panel.isVisible())) await opener.press("Enter");
  await expect(panel).toBeVisible();
  return panel;
}
