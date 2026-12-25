// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { readFile } from "node:fs/promises";
import type { Page } from "@playwright/test";
import { button, copy, expect, headersFor, language, planeCopy, screen, size, space, test } from "./helpers.js";

const READ = /\/api\/v1\/projects(\?|$)/;

/** Looks for a call and opens the row that leads to it. On a phone the list is behind a button. */
async function open(page: Page, typed: string, id: string) {
  if (size(page) === "phone") await button(page, "api-reference.list.open").click();
  await page.getByRole("searchbox", { name: copy("api-reference.list.search") }).fill(typed);
  await page
    .getByRole("navigation", { name: copy("api-reference.list.label") })
    .locator(`a[href$="/${id}/"]`)
    .click();
  await expect(page).toHaveURL(new RegExp(`/settings/api-reference/${id}/$`));
}

const downloaded = async (page: Page, kind: string) => {
  const name = copy("api-reference.download.one").replace("{name}", copy(`api-reference.download.${kind}`));
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByLabel(name, { exact: true }).click()]);
  return { name: file.suggestedFilename(), text: await readFile(await file.path(), "utf8") };
};

test("a person finds a call, tries it with a token of their own and downloads the reference", async ({
  visit,
}, info) => {
  const arabic = language() === "ar";
  test.skip(info.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  test.setTimeout(120_000);
  const page = await visit("manager");
  await page.goto("/settings/profile/api-tokens/");
  const headers = await headersFor(page);
  const making = await page.request.post("/api/pz/me/tokens/", {
    headers,
    data: {
      name: arabic ? "تجربة المرجع" : "Trying the reference",
      areas: { work: "read" },
      places: null,
      expires_at: new Date(Date.now() + 86_400_000).toISOString(),
    },
  });
  expect(making.ok()).toBe(true);
  const token = (await making.json()) as { id: string; secret: string };

  try {
    await page.getByRole("link", { name: copy("api-reference.title"), exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${space}/settings/api-reference/$`));
    await expect(page.getByRole("heading", { name: copy("api-reference.title"), level: 1 })).toBeVisible();
    await screen(page, "api-reference");

    const text = await downloaded(page, "text");
    expect(text.name).toBe("projectzero-api.md");
    expect(text.text).toContain("GET /projects");
    const openapi = await downloaded(page, "openapi");
    expect(openapi.name).toBe("projectzero-openapi.json");
    expect(JSON.parse(openapi.text).openapi).toMatch(/^3\.1/);

    await open(page, "/projects", "get_projects");
    await expect(page.getByText("PROJECTZERO_TOKEN").first()).toBeVisible();
    await screen(page, "api-reference-call");

    await page.getByRole("tab", { name: copy("api-reference.mode.try"), exact: true }).click();
    await button(page, "api-reference.try.send").click();
    await expect(page.getByText(copy("api-reference.try.token_needed"))).toBeVisible();
    await page.getByRole("textbox", { name: copy("api-reference.try.token") }).fill(token.secret);
    const [asked] = await Promise.all([
      page.waitForRequest((request) => READ.test(request.url())),
      button(page, "api-reference.try.send").click(),
    ]);
    const answer = page.getByRole("region", { name: copy("api-reference.said.title"), exact: true });
    await expect(answer.getByText("200", { exact: true })).toBeVisible();
    await expect(answer).toContainText('"identifier": "ORC"');
    expect((await asked.allHeaders()).cookie).toBeUndefined();
    await screen(page, "api-reference-answer");

    // The token stays in the page, and nothing of it is written down.
    const kept = await page.evaluate(() => JSON.stringify([location.href, { ...localStorage }, { ...sessionStorage }]));
    expect(kept).not.toContain(token.secret);
    await expect(page.getByText(token.secret)).toHaveCount(0);

    // Deleting asks once more, and here somebody thinks better of it.
    await open(page, "DELETE /projects/{project_id}/states/{state_id}", "delete_projects_states_by_id");
    let deletes = 0;
    page.on("request", (request) => (deletes += Number(request.method() === "DELETE")));
    await page.getByRole("tab", { name: copy("api-reference.mode.try"), exact: true }).click();
    await page.getByRole("textbox", { name: "project_id" }).fill("00000000-0000-0000-0000-000000000000");
    await page.getByRole("textbox", { name: "state_id" }).fill("00000000-0000-0000-0000-000000000000");
    await expect(page.getByRole("textbox", { name: copy("api-reference.try.token") })).toHaveValue(token.secret);
    await button(page, "api-reference.try.delete").click();
    const asking = page.getByRole("alertdialog", { name: copy("api-reference.try.sure") });
    await expect(asking).toBeVisible();
    await screen(page, "api-reference-delete");
    await asking.getByRole("button", { name: planeCopy("common", "cancel"), exact: true }).click();
    await expect(asking).toBeHidden();
    expect(deletes).toBe(0);

    await page.goBack();
    await expect(page).toHaveURL(/\/settings\/api-reference\/get_projects\/$/);
  } finally {
    await page.request.delete(`/api/pz/me/tokens/${token.id}/`, { headers });
  }
});
