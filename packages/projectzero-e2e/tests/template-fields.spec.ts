// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { button, copy, expect, language, screen, size, space, test } from "./helpers.js";

test("a bug template uses project choices and typed rules, with an explicit omission at preview", async ({
  visit,
}, info) => {
  const page = await visit("department");
  const lang = language();
  const phone = size(page) === "phone";
  const suffix = randomUUID().slice(0, 6);
  const projects = "/api/workspaces" + space + "/projects/";
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const post = async (url: string, data: object) => {
    const reply = await page.request.post(url, { headers, data });
    expect(reply.ok(), url + " " + (await reply.text())).toBe(true);
    return reply.json();
  };
  const { results } = await (await page.request.get("/api/pz/departments/")).json();
  const department = results.find((row: { code: string }) => row.code === "OPS").id;
  const name = (lang === "ar" ? "اختبار " : "Testing ") + suffix;
  const other = (lang === "ar" ? "التصميم " : "Design ") + suffix;
  const project = await post(projects, { name, identifier: "QA" + suffix.toUpperCase(), department });
  const remove = [projects + project.id + "/"];
  let run: string | undefined;
  const bug = { en: "Bug " + suffix, ar: "خلل " + suffix };
  const tier = { en: "Impact", ar: "الأثر" };
  const option = { en: "Urgent", ar: "عاجل" };
  const cost = { en: "Budget", ar: "الميزانية" };
  const deadline = { en: "Review date", ar: "تاريخ المراجعة" };
  const hidden = { en: "Read only field", ar: "حقل للقراءة فقط" };
  const scope = { project: project.id };
  const makeField = async (type: string, names: { en: string; ar: string }, extra = {}) =>
    post("/api/pz/fields/", { scope, type, name: names, ...extra });
  try {
    const target = await post(projects, { name: other, identifier: "UX" + suffix.toUpperCase(), department });
    remove.push(projects + target.id + "/");
    await post("/api/pz/projects/" + project.id + "/task-types/", {
      name_en: bug.en,
      name_ar: bug.ar,
      is_milestone: false,
    });
    const { roles } = await (
      await page.request.get("/api/pz/grants/", { params: { place: JSON.stringify(scope) } })
    ).json();
    const editor = roles.find((row: { key: string }) => row.key === "editor").id;
    const impact = await makeField("dropdown", tier, {
      required: true,
      options: [{ label: option, color: "#ff0000" }],
    });
    const money = await makeField("money", cost, { config: { currency: "SAR" } });
    const date = await makeField("date", deadline);
    const restricted = await makeField("text", hidden, { edit_roles: [editor] });
    expect(restricted.can_edit).toBe(false);
    const template = await post("/api/pz/templates/", { kind: "work_item", name: bug });
    const path = "/api/pz/templates/" + template.id + "/";
    remove.unshift(path);
    const moneyRule = "{{amount}} * 0.1";
    const bindings = {
      [impact.id]: { var: "impact" },
      [money.id]: { rule: moneyRule },
      [date.id]: { rule: "START" },
    };
    const variable = { key: "impact", type: "choice", name: tier, required: true, options_from: { field: impact.id } };
    const prepare = await page.request.patch(path, {
      headers,
      data: {
        draft_rev: template.draft_rev,
        draft: {
          ...template.draft,
          variables: [
            { key: "amount", name: { en: "Amount", ar: "المبلغ" }, type: "money", currency: "SAR", default: "120.00" },
            ...(phone ? [variable] : []),
          ],
          items: [
            {
              n: 1,
              title: "Check redirects",
              ...(phone ? { type: { name: bug.en } } : {}),
              fields: { [restricted.id]: { value: "restricted-marker" }, ...(phone ? bindings : {}) },
            },
          ],
        },
      },
    });
    expect(prepare.ok(), await prepare.text()).toBe(true);
    await page.goto(space + "/templates/" + template.id + "/");
    const aside = page.locator("aside").filter({ hasText: copy("templates.fields.project") });
    await aside.getByText(copy("templates.fields.choose"), { exact: true }).click();
    const pick = async (text: string) => {
      await page
        .getByPlaceholder(lang === "ar" ? "البحث عن مشاريع…" : "Search projects...")
        .last()
        .fill(text);
      await page.getByRole("option").filter({ hasText: text }).click();
    };
    await pick(name);
    const row = page.locator("#pz-item-1");
    if (!phone) {
      await row
        .getByRole("button")
        .filter({ hasText: copy("task-types.label") })
        .click();
      await page.getByRole("menuitem", { name: bug[lang] }).click();
    }
    await expect(row).toContainText(bug[lang]);
    await row.focus();
    await page.keyboard.press("Enter");
    const panel = page.locator("#pz-template-panel");
    const field = (which: typeof tier) => panel.getByRole("group", { name: which[lang], exact: true }).first();
    await expect(field(hidden)).toContainText(copy("templates.fields.read_only"));
    await expect(panel).not.toContainText("restricted-marker");
    if (!phone) {
      await expect(field(tier)).toContainText(copy("templates.fields.when_used"));
      await button(field(tier), "templates.fields.make").click();
      await button(field(cost), "templates.fields.rule").click();
      const input = field(cost).getByRole("textbox");
      const checked = page.waitForResponse(
        (r) => r.url().includes("/templates/rules/check/") && r.request().postDataJSON().rule === moneyRule
      );
      await input.fill(moneyRule);
      expect((await (await checked).json()).ok).toBe(true);
      await expect(input).toHaveCSS("direction", "ltr");
      await button(field(deadline), "templates.fields.rule").click();
      await button(field(deadline), "templates.editor.date_rule.calculate").click();
      const read = async () => (await (await page.request.get(path)).json()).draft;
      await expect.poll(async () => (await read()).items[0].fields).toMatchObject(bindings);
      const saved = await read();
      expect(saved.items[0].type).toEqual({ name: bug.en });
      expect(saved.variables[1]).toMatchObject(variable);
    } else {
      await expect(button(field(tier), "templates.fields.make")).toHaveCount(0);
    }
    await screen(page, "template-field-editor");
    await panel.focus();
    await page.keyboard.press("Escape");
    await page.getByRole("tab", { name: copy("templates.editor.preview.title") }).click();
    await page.locator("#pz-field-impact").click();
    const preview = page.waitForResponse(
      (r) =>
        r.url().includes(path + "preview/") &&
        r.request().postDataJSON()?.rows?.[0]?.values?.impact === impact.options[0].id
    );
    await page.getByRole("option", { name: option[lang], exact: true }).click();
    const reply = await preview;
    const { plan } = await reply.json();
    expect(plan.ok, JSON.stringify(plan.problems)).toBe(true);
    expect(plan.left_out).toContainEqual(expect.objectContaining({ at: "item:1.fields", what: "" }));
    const view = page.getByRole("region", { name: copy("templates.use.plan") });
    await expect(view).toContainText(option[lang]);
    await expect(view).toContainText(cost[lang]);
    await expect(view).toContainText("12");
    await expect(view).toContainText(deadline[lang]);
    await expect(view).toContainText(plan.left_out[0].why);
    await expect(view).not.toContainText("restricted-marker");
    await screen(page, "template-fields-plan");
    await page.screenshot({ path: info.outputPath("fields.png"), fullPage: true });
    const bad = page.waitForResponse(
      (r) => r.url().includes(path + "preview/") && r.request().postDataJSON()?.target?.project === target.id
    );
    await page.locator("aside").filter({ has: view }).getByText(name, { exact: true }).click();
    await pick(other);
    const missing = (await (await bad).json()).plan.problems.find(
      (one: { code: string }) => one.code === "type_missing"
    );
    await expect(view).toContainText(missing.message);
    await expect(row).toContainText(copy("templates.fields.missing"));
    await expect(view).not.toContainText(option[lang]);
    await post(path + "publish/", {});
    const rows = reply.request().postDataJSON().rows;
    const use = (destination: string) =>
      page.request.post(path + "runs/", {
        headers: { ...headers, "Idempotency-Key": randomUUID() },
        data: { target: { project: destination }, rows },
      });
    expect((await use(target.id)).status()).toBe(422);
    const success = await use(project.id);
    expect(success.status(), await success.text()).toBe(201);
    const created = await success.json();
    run = created.id;
    const id = created.instances[0].root.id;
    const { values } = await post("/api/pz/items/values/read/", { ids: [id] });
    expect(values[id][impact.id]).toBe(impact.options[0].id);
    expect(Number(values[id][money.id])).toBe(12);
    expect(values[id][date.id]).toBe(plan.items[0].fields[date.id]);
    expect(values[id][restricted.id]).toBeUndefined();
  } finally {
    if (run) await page.request.post("/api/pz/template-runs/" + run + "/undo/", { headers });
    await Promise.all(remove.map((url) => page.request.delete(url, { headers })));
  }
});
