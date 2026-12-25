// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { brandCss, tabIcon, withProductName } from "./brand";

test("the product name replaces the word and nothing inside other words", () => {
  assert.equal(withProductName("Welcome to Plane. Planes fly.", "Desk $& Co"), "Welcome to Desk $& Co. Planes fly.");
});

test("each theme gets its own colours", () => {
  const css = brandCss({ light: { "--brand-default": "#111111" }, dark: { "--brand-default": "#EEEEEE" } });
  assert.match(css, /^:root\[data-theme\*="light"\]\{--brand-default:#111111;/);
  assert.match(css, /:root\[data-theme\*="dark"\]\{--brand-default:#EEEEEE;/);
  assert.match(css, /\.bg-accent-primary\{--txt-inverse:var\(--txt-on-color\)\}$/);
});

test("the browser tab shows the organization's icon, then its logo, then the product's own", () => {
  const none = { favicon_url: null, logo_light_url: null, logo_dark_url: null };
  assert.equal(tabIcon({ favicon_url: "/icon", logo_light_url: "/light", logo_dark_url: "/dark" }), "/icon");
  assert.equal(tabIcon({ ...none, logo_light_url: "/light", logo_dark_url: "/dark" }), "/light");
  assert.equal(tabIcon({ ...none, logo_dark_url: "/dark" }), "/dark");
  assert.match(decodeURIComponent(tabIcon(none)), /^data:image\/svg\+xml,<svg .*<\/svg>$/);
});
