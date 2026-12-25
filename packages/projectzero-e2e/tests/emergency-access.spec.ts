// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import { button, copy, expect, language, screen, space, test } from "./helpers.js";

const headers = async (page: Page) => {
  const { csrf_token } = await (await page.request.get("/auth/get-csrf-token/")).json();
  return { "X-CSRFToken": csrf_token, Origin: new URL(page.url()).origin };
};

test("emergency item displays pictures on its own page and can be given back immediately", async ({ visit }, info) => {
  const ar = language() === "ar";
  test.skip(info.project.name !== (ar ? "chromium-phone-ar" : "chromium-desktop"));
  const manager = await visit("manager");
  const admin = await visit("admin");
  const ownerHeaders = await headers(manager);
  const adminHeaders = await headers(admin);
  const projects = `/api/workspaces${space}/projects/`;
  const rows = (await (await manager.request.get(projects)).json()) as { id: string; identifier: string }[];
  const project = rows.find((row) => row.identifier === "ORC")!;
  const url = projects + project.id + "/issues/";
  const name = (ar ? "تقرير الجرد " : "Inventory report ") + randomUUID().slice(0, 6);
  const description = randomUUID();
  const comment = randomUUID();
  const html = (id: string) =>
    `<p>${ar ? "المرفق" : "Receipt"}</p><image-component src="${id}" width="35%" id="${randomUUID()}"></image-component>`;
  const created = await manager.request.post(url, {
    headers: ownerHeaders,
    data: { name, description_html: html(description) },
  });
  expect(created.status(), await created.text()).toBe(201);
  const { id, sequence_id } = await created.json();
  const number = "ORC-" + sequence_id;
  const item = "/api/pz/items/" + number + "/";
  const grant = item + "emergency-access/";
  try {
    const posted = await manager.request.post(url + id + "/comments/", {
      headers: ownerHeaders,
      data: { comment_html: html(comment) },
    });
    expect(posted.status(), await posted.text()).toBe(201);
    const reason = ar ? "مراجعة إيصالات الجرد" : "Review inventory receipts";
    const opened = await admin.request.post(grant, { headers: adminHeaders, data: { reason } });
    expect(opened.status(), await opened.text()).toBe(201);
    // Cedar runs without an object store. Only the picture bytes are supplied here.
    // The API suite separately exercises actual grants and uploaded asset ownership on these URLs.
    const receipt = await manager.evaluate((ref) => {
      const paper = document.createElement("canvas");
      paper.width = 360;
      paper.height = 144;
      const ctx = paper.getContext("2d")!;
      ctx.direction = "ltr";
      ctx.fillStyle = "#f3f7f6";
      ctx.fillRect(0, 0, 360, 144);
      ctx.fillStyle = "#16685c";
      ctx.font = "bold 24px sans-serif";
      ctx.fillText(ref, 24, 44);
      ctx.fillStyle = "#9ebfb7";
      for (const [index, width] of [300, 182, 248].entries()) ctx.fillRect(24, 68 + index * 22, width, 7);
      return paper.toDataURL().split(",")[1];
    }, number);
    const pictureIds = new Set<string>();
    await admin.route(
      (candidate) => candidate.pathname === item && candidate.searchParams.has("picture"),
      async (route) => {
        const image = new URL(route.request().url()).searchParams.get("picture")!;
        pictureIds.add(image);
        await route.fulfill({
          contentType: "image/png",
          body: Buffer.from(receipt, "base64"),
        });
      }
    );
    await admin.emulateMedia({ colorScheme: ar ? "dark" : "light" });
    await admin.goto(`${space}/item-view/${number}/`);
    await expect(admin.getByRole("heading", { name })).toBeVisible();
    await expect(admin.getByText(copy("emergency.limited"))).toBeVisible();
    await expect.poll(() => pictureIds).toEqual(new Set([description, comment]));
    await expect
      .poll(() =>
        admin
          .locator('img[src*="picture="]')
          .evaluateAll((images) => images.filter((image) => (image as HTMLImageElement).naturalWidth === 360).length)
      )
      .toBeGreaterThanOrEqual(2);
    await expect(admin.locator('[contenteditable="true"]')).toHaveCount(0);
    await screen(admin, "emergency-end");
    await admin.screenshot({ path: info.outputPath("emergency.png"), animations: "disabled" });
    await button(admin, "emergency.banner.end").click();
    await expect(admin.getByText(copy("emergency.banner.ended"))).toBeVisible();
    await expect(admin.getByText(name, { exact: true })).toHaveCount(0);
    await expect(admin.getByText(reason, { exact: false })).toHaveCount(0);
    expect((await admin.request.get(item)).status()).toBe(404);
    await admin.reload();
    await expect(admin.getByText(copy("common.not_found.title"), { exact: true })).toBeVisible();
  } finally {
    await admin.request.delete(grant, { headers: adminHeaders });
    await manager.request.delete(url + id + "/", { headers: ownerHeaders });
  }
});
