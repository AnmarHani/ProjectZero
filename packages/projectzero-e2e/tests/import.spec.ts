// SPDX-License-Identifier: AGPL-3.0-only

import { button, copy, expect, screen, space, test } from "./helpers.js";

test("a file becomes work items after a check, and taking it back removes them", async ({ visit }, info) => {
  test.skip(info.project.name !== "chromium-desktop");
  const page = await visit("manager");
  const projectsUrl = `/api/workspaces${space}/projects/`;
  const projects = (await (await page.request.get(projectsUrl)).json()) as { id: string; identifier: string }[];
  const { id } = projects.find(({ identifier }) => identifier === "ORC")!;
  const names = ["Prune the pear trees", "Sharpen the shears"].map((name) => `${name} ${Date.now().toString(36)}`);
  const there = async () => {
    const list = await page.request.get(`${projectsUrl}${id}/issues/?per_page=100`);
    const { results } = (await list.json()) as { results: { name: string }[] };
    return results.filter(({ name }) => names.includes(name)).length;
  };

  await page.goto(`${space}/projects/${id}/issues/`);
  await button(page, "imports.import").click();
  const dialog = page.getByRole("dialog", { name: copy("imports.title").replace("{project}", "\u2068Orchard\u2069") });
  await dialog.locator('input[type="file"]').setInputFiles({
    name: "garden.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(`Title,Description\n${names.join(",Before the frost\n")},Ask the workshop\n`),
  });
  await expect(dialog.getByRole("heading", { name: copy("imports.columns.title"), exact: true })).toBeVisible();
  await screen(page, "import-columns");
  await button(dialog, "imports.to_check").click();
  await expect(dialog.getByRole("status")).toHaveText("2 of 2 rows can be imported.");
  await Promise.all(names.map((name) => expect(dialog.getByRole("cell", { name, exact: true })).toBeVisible()));
  await screen(page, "import-check");
  // The check has made nothing.
  expect(await there()).toBe(0);

  await dialog.getByRole("button", { name: "Import 2 work items", exact: true }).click();
  await expect(dialog.getByRole("status")).toHaveText("2 work items were made.", { timeout: 60_000 });
  expect(await there()).toBe(2);
  await screen(page, "import-done");

  await button(dialog, "imports.undo.action").click();
  const question = page
    .getByRole("alertdialog")
    .or(page.getByRole("dialog"))
    .filter({ hasText: copy("imports.undo.title") });
  await expect(question).toBeVisible();
  expect(await there()).toBe(2);
  await button(question, "imports.undo.action").click();
  await expect(dialog.getByRole("status")).toHaveText("2 work items were deleted.", { timeout: 60_000 });
  expect(await there()).toBe(0);
  await expect(button(dialog, "imports.undo.action")).toHaveCount(0);
});
