// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { brandCss, letterIcon, withProductName } from "./brand";

test("the product name replaces the word and nothing inside other words", () => {
  assert.equal(withProductName("Welcome to Plane. Planes fly.", "Desk $& Co"), "Welcome to Desk $& Co. Planes fly.");
});

test("each theme gets its own colours", () => {
  const css = brandCss({ light: { "--brand-default": "#111111" }, dark: { "--brand-default": "#EEEEEE" } });
  assert.match(css, /^:root\[data-theme\*="light"\]\{--brand-default:#111111;/);
  assert.match(css, /:root\[data-theme\*="dark"\]\{--brand-default:#EEEEEE;/);
  assert.match(css, /\.bg-accent-primary\{--txt-inverse:var\(--txt-on-color\)\}$/);
});

test("the letter icon is valid for any name", () => {
  const drawing = (name: string) => decodeURIComponent(letterIcon(name, "#0B6B6B"));
  assert.match(drawing("  orgDesk"), />O<\/text>/);
  assert.match(drawing("مكتب"), />م<\/text>/);
  assert.match(drawing("<script>"), /middle"><\/text>/);
  assert.match(drawing(""), /middle"><\/text>/);
});
