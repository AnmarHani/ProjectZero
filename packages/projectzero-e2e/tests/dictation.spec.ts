// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { Locator, Page } from "@playwright/test";
import {
  button,
  copy,
  describeDashboard,
  expect,
  language,
  newWorkItem,
  openAssistant,
  screen,
  space,
  test,
} from "./helpers.js";

type Probe = {
  starts: number;
  aborts: number;
  lang: string;
  speak: (text: string) => void;
  fail: () => void;
  late: () => void;
};

declare global {
  interface Window {
    dictationProbe: Probe;
  }
}

async function installSpeech(page: Page, mode: "standard" | "webkit" | "absent") {
  await page.addInitScript((mock) => {
    const probe: Probe = { starts: 0, aborts: 0, lang: "", speak: () => {}, fail: () => {}, late: () => {} };
    window.dictationProbe = probe;

    class Recognition {
      lang = "";
      onstart: (() => void) | null = null;
      onend: (() => void) | null = null;
      onerror: ((event: { error: string }) => void) | null = null;
      onresult: ((event: { results: { isFinal: boolean; 0: { transcript: string } }[] }) => void) | null = null;

      start() {
        probe.starts++;
        probe.lang = this.lang;
        const { onresult, onend } = this;
        probe.speak = (transcript) => onresult?.({ results: [{ isFinal: true, 0: { transcript } }] });
        probe.late = () => {
          probe.speak("Late synthetic speech");
          onend?.();
        };
        probe.fail = () => this.onerror?.({ error: "not-allowed" });
        this.onstart?.();
      }

      stop() {
        this.onend?.();
      }

      abort() {
        probe.aborts++;
      }
    }

    Object.defineProperty(window, "SpeechRecognition", {
      configurable: true,
      value: mock === "standard" ? Recognition : undefined,
    });
    Object.defineProperty(window, "webkitSpeechRecognition", {
      configurable: true,
      value: mock === "webkit" ? Recognition : undefined,
    });
  }, mode);
  await page.reload();
}

function requestsToAi(page: Page) {
  const calls: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (request.method() === "POST" && (path.startsWith("/api/pz/ai/") || path === "/api/pz/dashboards/ai-draft/")) {
      calls.push(path);
    }
  });
  return calls;
}

async function start(page: Page, scope: Page | Locator) {
  const mic = button(scope, "ai.dictation.open");
  await mic.press("Enter");
  const consent = button(scope, "ai.dictation.start");
  await expect(consent).toBeFocused();
  await expect(consent).toHaveAccessibleDescription(copy("ai.dictation.disclosure.browser"));
  await expect.poll(() => page.evaluate(() => window.dictationProbe.starts)).toBe(0);
  await consent.press("Enter");
  await expect(scope.getByText(copy("ai.dictation.listening"), { exact: true })).toBeVisible();
  expect(await page.evaluate(() => window.dictationProbe.lang)).toBe(language() === "ar" ? "ar-SA" : "en-US");
}

test("assistant dictation asks permission and keeps an editable message until it is sent", async ({ visit }, info) => {
  const arabic = language() === "ar";
  test.skip(info.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const calls = requestsToAi(page);
  const typed = arabic ? "تابع" : "Review";
  const spoken = arabic ? "خطة الأسبوع" : "the weekly plan";
  await installSpeech(page, "absent");
  let panel = await openAssistant(page);
  let field = panel.getByRole("textbox", { name: copy("assistant.field"), exact: true });
  await button(panel, "ai.dictation.open").press("Enter");
  await expect(panel.getByText(copy("ai.dictation.why.missing"))).toBeVisible();
  await expect(button(panel, "ai.dictation.start")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(panel.getByText(copy("ai.dictation.why.missing"))).toBeHidden();
  await field.fill(typed);
  await expect(button(panel, "assistant.send")).toBeEnabled();

  await installSpeech(page, arabic ? "webkit" : "standard");
  panel = await openAssistant(page);
  field = panel.getByRole("textbox", { name: copy("assistant.field"), exact: true });
  await field.fill(typed);
  const mic = button(panel, "ai.dictation.open");
  await mic.press("Enter");
  await button(panel, "ai.dictation.cancel").press("Enter");
  await expect(mic).toBeFocused();
  await start(page, panel);
  await screen(page, "assistant-dictation-listening");
  await page.evaluate((text) => window.dictationProbe.speak(text), spoken);
  await field.fill(typed + " ✓");
  await button(panel, "ai.dictation.stop").press("Enter");
  await expect(field).toHaveValue(`${typed} ✓ ${spoken}`);

  await mic.press("Enter");
  await page.evaluate(() => window.dictationProbe.fail());
  await expect(panel.getByText(copy("ai.dictation.permission"), { exact: true })).toBeVisible();
  await mic.press("Enter");
  await button(panel, "ai.dictation.cancel").press("Enter");
  await page.evaluate(() => window.dictationProbe.late());
  await expect(field).toHaveValue(`${typed} ✓ ${spoken}`);

  await mic.press("Enter");
  const before = await page.evaluate(() => window.dictationProbe.aborts);
  await field.press("Escape");
  await expect(panel).toBeHidden();
  await expect.poll(() => page.evaluate(() => window.dictationProbe.aborts)).toBe(before + 1);
  await page.evaluate(() => window.dictationProbe.late());
  expect(calls).toEqual([]);
});

test("dashboard and description prompts reuse dictation without generating an answer", async ({ visit }, info) => {
  const arabic = language() === "ar";
  test.skip(info.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("manager");
  const calls = requestsToAi(page);
  await page.goto(`${space}/dashboards/`);
  await installSpeech(page, arabic ? "webkit" : "standard");
  const spoken = arabic ? "حسب الأولوية" : "by priority";
  const draft = arabic ? "المهام" : "Work items";

  await describeDashboard(page);
  const dashboard = page.getByRole("dialog", { name: copy("dashboards.ai.build"), exact: true });
  const prompt = dashboard.getByRole("textbox", { name: copy("dashboards.ai.prompt"), exact: true });
  await prompt.fill(draft);
  await start(page, dashboard);
  await page.evaluate((text) => window.dictationProbe.speak(text), spoken);
  await button(dashboard, "ai.dictation.stop").press("Enter");
  await expect(prompt).toHaveValue(`${draft} ${spoken}`);
  await page.keyboard.press("Escape");
  await expect(dashboard).toBeHidden();

  const projects = await page.request.get(`/api/workspaces${space}/projects/`);
  expect(projects.ok()).toBe(true);
  const orchard = ((await projects.json()) as { id: string; identifier: string }[]).find((p) => p.identifier === "ORC");
  expect(orchard).toBeDefined();
  await page.goto(`${space}/projects/${orchard!.id}/issues/`);
  await newWorkItem(page).click();
  const form = page.getByRole("dialog").filter({ has: page.locator('input[name="name"]') });
  await form.locator('input[name="name"]').fill(draft);
  await button(form, "ai.from_title").click();
  const instruction = page.getByRole("textbox", { name: copy("ai.instruction"), exact: true });
  await instruction.fill(draft);
  await start(page, page);
  await page.evaluate((text) => window.dictationProbe.speak(text), spoken);
  await button(page, "ai.dictation.stop").press("Enter");
  await expect(instruction).toHaveValue(`${draft} ${spoken}`);
  expect(calls).toEqual([]);
});
