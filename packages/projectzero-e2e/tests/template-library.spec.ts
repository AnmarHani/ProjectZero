/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { button, copy, expect, screen, space, test } from "./helpers.js";

test("a reader can filter examples and inspect a published template without creating work", async ({ visit }) => {
  const page = await visit("manager");
  await page.goto(`${space}/templates/`);
  const tab = (origin: string) => page.getByRole("tab", { name: copy("templates.origin." + origin), exact: true });
  await tab("examples").click();
  const result = await page.request.get("/api/pz/templates/?origin=examples&order=name");
  expect(result.ok()).toBeTruthy();
  const { results } = (await result.json()) as { results: { name: { label: string }; counts: { items: number } }[] };
  const example = results.find((item) => item.counts.items > 0)!;
  const search = page.getByRole("searchbox", { name: copy("templates.search") });
  await search.fill("missing-template-9345");
  await expect(page.getByText(copy("templates.none_found"), { exact: true })).toBeVisible();
  await search.fill(example.name.label);
  const row = page.getByRole("button", { name: example.name.label, exact: true });
  await row.click();
  const dialog = page.getByRole("dialog", { name: example.name.label });
  await expect(dialog.getByRole("listitem")).toHaveCount(example.counts.items);
  await expect(button(dialog, "templates.use.action")).toBeEnabled();
  await screen(page, "template-outline");
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await tab("mine").click();
  await expect(search).toHaveValue(example.name.label);
  await tab("examples").click();
  await page.reload();
  await expect(tab("examples")).toHaveAttribute("aria-selected", "true");
  await expect(row).toBeVisible();
  await screen(page, "template-library");
  await tab("all").click();
});
