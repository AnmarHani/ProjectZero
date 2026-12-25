// SPDX-License-Identifier: AGPL-3.0-only

import { button, copy, expect, screen, space, test } from "./helpers.js";

const STEPS = ["look", "language", "people", "departments", "teams", "sign_in", "email", "ai", "example", "way_back"];

test("an admin skips the whole setup guide, and nothing is made or marked as done", async ({ visit }, info) => {
  test.skip(info.project.name !== "chromium-desktop");
  const page = await visit("admin");
  const read = async () => {
    const answers = await Promise.all(
      ["guide", "example", "way-back"].map((part) => page.request.get(`/api/pz/setup/${part}/`))
    );
    const [guide, ...made] = await Promise.all(answers.map((answer) => answer.json()));
    return { done: guide.steps.filter(({ state }: { state: string }) => state === "done").length as number, made };
  };
  const before = await read();
  const steps = page.getByRole("navigation", { name: copy("setup.guide.steps"), exact: true });
  const progress = copy("setup.guide.done_of")
    .replace("{done}", String(before.done))
    .replace("{all}", String(STEPS.length));

  await page.goto(`${space}/setup/?step=${STEPS[0]}`);
  /* oxlint-disable no-await-in-loop -- one step after the other */
  for (const step of STEPS) {
    await expect(page.getByRole("heading", { name: copy(`setup.steps.${step}.title`), exact: true })).toBeVisible();
    if (step === "look") await screen(page, "setup-guide");
    await button(page, "setup.skip").click();
  }
  /* oxlint-enable no-await-in-loop */
  const title = new RegExp(copy("setup.end.title").replace("{product}", ".+"));
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await expect(page.getByText(progress, { exact: true })).toBeVisible();
  await screen(page, "setup-end");
  expect(await read()).toEqual(before);

  // What was skipped stays open, and one can come back to it.
  const skipped = copy("setup.guide.state.skipped").replace("{step}", copy("setup.steps.example.short"));
  await expect(steps.getByRole("button", { name: skipped, exact: true })).toBeVisible();
  await button(page, "setup.steps.example.short").click();
  await expect(page.getByRole("heading", { name: copy("setup.steps.example.title"), exact: true })).toBeVisible();

  const member = await visit("member");
  await member.goto(`${space}/setup/`);
  await expect(member.getByRole("heading", { name: copy("common.not_found.title"), exact: true })).toBeVisible();
  await expect(member.getByRole("navigation", { name: copy("setup.guide.steps"), exact: true })).toHaveCount(0);
});
