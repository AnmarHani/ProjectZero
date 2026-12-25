// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { copy, expect, language, space, test } from "./helpers.js";

test("an article shows a picture of its page, in the language and theme of the person, or a drawing without one", async ({
  visit,
}, info) => {
  const arabic = language() === "ar";
  test.skip(info.project.name !== (arabic ? "chromium-phone-ar" : "chromium-desktop"));
  const page = await visit("member");

  await page.goto(`${space}/help/inbox/`);
  const still = page.locator('img[src^="/help/"]');
  await expect(still).toHaveAttribute("src", `/help/inbox-${language()}-light.webp`);
  await expect
    .poll(() => still.evaluate((picture: HTMLImageElement) => picture.complete && picture.naturalWidth))
    .toBe(1280);
  await expect(page.getByRole("img", { name: copy("help.drawings.mail") })).toHaveCount(0);

  // A picture that cannot be loaded gives way to the drawing of the article.
  await page.route("**/help/personal-tasks-*.webp", (route) => route.fulfill({ status: 404 }));
  await page.goto(`${space}/help/personal-tasks/`);
  await expect(page.getByRole("img", { name: copy("help.drawings.month") })).toBeVisible();
  await expect(page.locator('img[src^="/help/"]')).toHaveCount(0);
});
