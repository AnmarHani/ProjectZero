// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

type Line = { n: number; text: string; about: string; to: "en" | "ar"; context?: string };
type Result = { n: number; text: string };
type Stream = { calls: Line[][]; aborted: boolean; reply: (lines: Result[], complete: boolean) => void };
declare global {
  interface Window {
    formTranslation: Stream;
  }
}

// Control the timing of the response only. Exercise the real builder, fetch body, event parser,
// form updates, language switch and AbortSignal without contacting a translation provider.
async function simulateTranslation(page: Page) {
  // Expose the button on a disposable instance with no configured AI provider.
  await page.route("**/api/instances/", async (route) => {
    const response = await route.fetch();
    const json = await response.json();
    json.config.has_llm_configured = true;
    await route.fulfill({ response, json });
  });
  await page.route("**/api/pz/ai/fill**", (route) => route.abort());
  await page.addInitScript(() => {
    const original = window.fetch.bind(window);
    const stream: Stream = {
      calls: [],
      aborted: false,
      reply: () => {
        throw new Error("No active translation");
      },
    };
    window.formTranslation = stream;
    window.fetch = async (input, init) => {
      const url = new URL(input instanceof Request ? input.url : String(input), location.href);
      if (url.pathname !== "/api/pz/ai/fill") return original(input, init);
      const { lines } = JSON.parse(String(init?.body)) as { lines: Line[] };
      stream.calls.push(lines);
      stream.aborted = false;
      const body = new ReadableStream<Uint8Array>({
        start(controller) {
          let closed = false;
          const emit = (name: string, data: object) =>
            controller.enqueue(new TextEncoder().encode(`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`));
          stream.reply = (results, complete) => {
            for (const result of results) emit("line", result);
            if (complete) {
              closed = true;
              emit("done", { failed: [] });
              controller.close();
            }
          };
          init?.signal?.addEventListener(
            "abort",
            () => {
              if (closed) return;
              stream.aborted = true;
              controller.close();
            },
            { once: true }
          );
        },
      });
      return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
    };
  });
}

const question = "Which device?";
const help = "Select your main device.";
const choice = "Laptop";
const budget = "ما الميزانية؟";
const questions = [
  question,
  "Model",
  "Color",
  "Office",
  "Warranty",
  "Delivery date",
  "Team",
  "Floor",
  "Contact",
  budget,
].map((text, index) => ({
  key: `q${index + 1}`,
  field_id: null,
  type: index === 0 ? "dropdown" : "text",
  label: index === 9 ? { en: "", ar: text } : { en: text, ar: "" },
  help: { en: index === 0 ? help : "", ar: "" },
  required: false,
  options:
    index === 0
      ? [
          { key: "portable", id: null, label: { en: choice, ar: "" } },
          { key: "desktop", id: null, label: { en: "Desktop", ar: "حاسوب مكتبي" } },
        ]
      : [],
}));

test("one Translate fills ten questions across both languages, preserves edits, and supports Undo and Stop", async ({
  visit,
}, info) => {
  test.skip(info.project.use.hasTouch === true, "The request type builder is read-only on phones.");
  const page = await visit("department");
  await simulateTranslation(page);
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const { results } = (await (await page.request.get("/api/pz/departments/")).json()) as {
    results: { id: string; code: string }[];
  };
  const department = results.find((row) => row.code === "OPS")!;
  const suffix = randomUUID().slice(0, 6);
  const name = { en: "Device order " + suffix, ar: "طلب جهاز " + suffix };
  const created = await page.request.post(`/api/pz/departments/${department.id}/request-types/`, {
    headers,
    data: { name, icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } } },
  });
  expect(created.status(), await created.text()).toBe(201);
  const { id } = await created.json();
  const endpoint = `/api/pz/request-types/${id}/`;
  try {
    const updated = await page.request.patch(endpoint, {
      headers,
      data: {
        draft: {
          form: { sections: [{ key: "devices", title: { en: "Device", ar: "الجهاز" }, questions }] },
          chain: { steps: [] },
        },
      },
    });
    expect(updated.ok(), await updated.text()).toBe(true);
    let writes = 0;
    page.on("request", (request) => {
      if (request.method() === "PATCH" && new URL(request.url()).pathname === endpoint) writes += 1;
    });
    const savedQuestion = async () => {
      const result = await (await page.request.get(endpoint)).json();
      expect(result.version).toBeNull();
      return result.draft.form.sections[0].questions[0];
    };
    await page.goto(`${space}/departments/OPS/request-types/${id}`);
    const tabs = page.getByRole("tablist", { name: copy("request-types.form.language") });
    const arabic = tabs.getByRole("tab", { name: "العربية" });
    await arabic.click();
    await page.getByText(question, { exact: true }).click();
    const label = page.getByLabel(copy("request-types.form.question"), { exact: true });
    const hint = page.getByLabel(copy("request-types.form.help"), { exact: true });
    const laptop = page.getByPlaceholder(choice, { exact: true });
    const translate = page.getByRole("button", { name: language() === "ar" ? /^ترجمة / : /^Translate / });
    const send = (lines: Result[], complete = false) =>
      page.evaluate(({ rows, done }) => window.formTranslation.reply(rows, done), { rows: lines, done: complete });
    await expect(translate).toHaveCount(1);
    await expect(translate).toHaveAccessibleName(/12|١٢/);
    await translate.click();
    await expect(button(page, "ai.stop")).toBeVisible();
    const calls = await page.evaluate(() => window.formTranslation.calls);
    expect(calls).toHaveLength(1);
    const [lines] = calls;
    expect(lines).toHaveLength(12);
    expect(lines.filter((line) => line.about === "question")).toHaveLength(10);
    const line = (text: string) => lines.find((one) => one.text === text)!;
    expect(line(choice)).toMatchObject({ about: "option", context: question, to: "ar" });
    expect(line(help)).toMatchObject({ about: "help", context: question, to: "ar" });
    expect(line(budget)).toMatchObject({ about: "question", to: "en" });
    expect(lines.some((one) => one.text === "Desktop")).toBe(false);

    await send([{ n: line(choice).n, text: "حاسوب محمول" }]);
    await expect(laptop).toHaveValue("حاسوب محمول");
    await label.fill("ما الجهاز المطلوب؟");
    const answers: Record<string, string> = {
      [budget]: "Budget",
      [help]: "اختر جهازك الأساسي.",
      [question]: "أي جهاز؟",
      Model: "الطراز",
      Color: "اللون",
      Office: "المكتب",
      Warranty: "الضمان",
      "Delivery date": "تاريخ التسليم",
      Team: "الفريق",
      Floor: "الطابق",
      Contact: "جهة الاتصال",
    };
    await send(
      lines.filter((one) => one.text !== choice).map((one) => ({ n: one.n, text: answers[one.text] })),
      true
    );
    await expect(button(page, "ai.fill.undo")).toBeVisible();
    await expect(label).toHaveValue("ما الجهاز المطلوب؟");
    await expect(hint).toHaveValue("اختر جهازك الأساسي.");
    await expect(page.getByText(copy("ai.fill.proposed"), { exact: true }).first()).toBeVisible();
    await laptop.fill("حاسوب شخصي محمول");
    await tabs.getByRole("tab", { name: /English/ }).click();
    await expect(page.getByText("Budget", { exact: true })).toBeVisible();
    await arabic.click();
    await expect(button(page, "ai.fill.keep")).toBeVisible();
    await expect(button(page, "request-types.publish.button")).toBeDisabled();
    await expect(page.getByText(copy("ai.fill.paused"))).toBeVisible();
    // Reconnect normally forces an immediate save. Reviewing must suppress even this path.
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await page.screenshot({ path: info.outputPath("translate.png"), animations: "disabled" });
    expect((await savedQuestion()).help.ar).toBe("");
    expect(writes).toBe(0);
    await button(page, "ai.fill.undo").click();
    await expect(hint).toHaveValue("");
    await expect(laptop).toHaveValue("حاسوب شخصي محمول");
    await expect(label).toHaveValue("ما الجهاز المطلوب؟");
    await expect(page.getByText("Model", { exact: true })).toBeVisible();
    await expect(translate).toHaveAccessibleName(/10|١٠/);
    await expect.poll(savedQuestion).toMatchObject({
      label: { ar: "ما الجهاز المطلوب؟" },
      help: { ar: "" },
    });
    expect((await savedQuestion()).options[0].label.ar).toBe("حاسوب شخصي محمول");
    expect(writes).toBe(1);

    await translate.click();
    await expect(button(page, "ai.stop")).toBeVisible();
    const second = await page.evaluate(() => window.formTranslation.calls);
    expect(second).toHaveLength(2);
    expect(second[1]).toHaveLength(10);
    await send([{ n: second[1].find((one) => one.text === help)!.n, text: "اختر جهازًا." }]);
    await expect(hint).toHaveValue("اختر جهازًا.");
    await button(page, "ai.stop").click();
    expect(await page.evaluate(() => window.formTranslation.aborted)).toBe(true);
    await expect(hint).toHaveValue("اختر جهازًا.");
    await expect(page.getByText("Model", { exact: true })).toBeVisible();
    await expect(button(page, "ai.fill.undo")).toBeVisible();
    await screen(page, "form-translate");
    expect((await savedQuestion()).help.ar).toBe("");
    expect(writes).toBe(1);
    await button(page, "ai.fill.keep").click();
    await expect.poll(async () => (await savedQuestion()).help.ar).toBe("اختر جهازًا.");
    expect(writes).toBe(2);
    await expect(button(page, "ai.fill.undo")).toHaveCount(0);
    await expect(page.getByText(copy("ai.fill.proposed"))).toHaveCount(0);
    await expect(button(page, "request-types.publish.button")).toBeEnabled();
  } finally {
    await page.request.delete(endpoint, { headers });
  }
});
