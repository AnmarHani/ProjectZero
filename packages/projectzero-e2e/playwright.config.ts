// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { defineConfig } from "@playwright/test";

const sizes = { desktop: { width: 1440, height: 900 }, phone: { width: 390, height: 844 } };

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  forbidOnly: true,
  retries: 0,
  timeout: 150_000,
  expect: { timeout: 12_000 },
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:18074",
    browserName: "chromium",
    launchOptions: { executablePath: process.env.CHROMIUM_EXECUTABLE },
    actionTimeout: 12_000,
    reducedMotion: "reduce",
    timezoneId: "Asia/Riyadh",
    serviceWorkers: "block",
    screenshot: "only-on-failure",
  },
  projects: Object.entries(sizes).flatMap(([size, viewport]) =>
    ["en", "ar"].map((locale) => ({
      name: `chromium-${size}${locale === "ar" ? "-ar" : ""}`,
      use: { viewport, locale, isMobile: size === "phone", hasTouch: size === "phone" },
    }))
  ),
});
