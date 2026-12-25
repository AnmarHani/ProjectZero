// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import { choose, copy, expect, language, screen, space, test } from "./helpers.js";

type Step = {
  key: string;
  name: { en: string; ar: string };
  rule: "any";
  approvers: { kind: "role"; role: "department_manager" }[];
  alternative?: { kind: "person"; id: string }[];
  target?: { minutes: number } | null;
  hand_over?: boolean;
};

test("approval settings save a time target, alternative and hand-over together", async ({ visit }, info) => {
  test.skip(info.project.use.hasTouch === true);
  const page = await visit("department");
  const { csrf_token } = (await (await page.request.get("/auth/get-csrf-token/")).json()) as { csrf_token: string };
  const headers = { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
  const { results } = (await (await page.request.get("/api/pz/departments/")).json()) as {
    results: { id: string; code: string }[];
  };
  const department = results.find(({ code }) => code === "OPS");
  if (!department) throw new Error("Cedar needs the Operations department");
  const me = (await (await page.request.get("/api/users/me/")).json()) as { id: string; display_name: string };
  const suffix = randomUUID().slice(0, 8);
  const created = await page.request.post(`/api/pz/departments/${department.id}/request-types/`, {
    headers,
    data: {
      name: { en: "Review request " + suffix, ar: "طلب مراجعة " + suffix },
      icon: { in_use: "icon", icon: { name: "laptop", color: "#6d7b8a" } },
    },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: string };
  const api = `/api/pz/request-types/${id}/`;
  const key = randomUUID();
  const initialSteps: Step[] = [
    {
      key,
      name: { en: "Manager", ar: "المدير" },
      rule: "any",
      approvers: [{ kind: "role", role: "department_manager" }],
    },
    {
      key: randomUUID(),
      name: { en: "Budget", ar: "الميزانية" },
      rule: "any",
      approvers: [{ kind: "role", role: "department_manager" }],
    },
  ];
  const readStep = async () => {
    const response = await page.request.get(api);
    expect(response.ok()).toBe(true);
    const { draft } = (await response.json()) as { draft: { chain: { steps: Step[] } } };
    return draft.chain.steps.find((step) => step.key === key);
  };
  try {
    const saved = await page.request.patch(api, {
      headers,
      data: { draft: { form: { sections: [] }, chain: { steps: initialSteps } } },
    });
    expect(saved.ok()).toBe(true);
    await page.emulateMedia({ colorScheme: language() === "ar" ? "dark" : "light" });
    await page.goto(`${space}/departments/${department.code}/request-types/${id}/?tab=approval`);
    const panel = page.getByRole("group", {
      name: copy("request-types.approval.step").replace("{number}", "1"),
      exact: true,
    });
    const handover = panel.getByRole("switch", { name: copy("request-types.approval.handover.label"), exact: true });
    const target = panel.getByRole("textbox", { name: copy("request-types.approval.target.label"), exact: true });
    await expect(handover).toBeDisabled();
    await expect(panel.getByText(copy("request-types.approval.handover.needs_target"), { exact: true })).toBeVisible();

    const alternatives = panel.locator('input[role="combobox"]').last();
    await alternatives.fill(me.display_name);
    await page
      .getByRole("listbox", { name: copy("request-types.approval.alternative.label"), exact: true })
      .getByRole("option")
      .filter({ hasText: me.display_name })
      .click();
    await page.keyboard.press("Escape");
    await choose(
      page,
      panel.getByRole("combobox", { name: copy("request-types.approval.target.unit"), exact: true }),
      copy("request-types.approval.target.days")
    );
    await target.fill("2");
    await target.press("Tab");
    await expect(handover).toBeEnabled();
    await handover.click();
    await expect.poll(readStep).toMatchObject({
      alternative: [{ kind: "person", id: me.id }],
      target: { minutes: 960 },
      hand_over: true,
    });

    await page.reload();
    await expect(target).toHaveValue("2");
    await expect(handover).toBeChecked();
    await screen(page, "approval-step-handover");
    await target.fill("");
    await target.press("Tab");
    await expect(handover).toBeDisabled();
    await expect.poll(readStep).toMatchObject({ target: null, hand_over: false });
  } finally {
    await page.request.delete(api, { headers });
  }
});
