/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { timerMenuAfter } from "./timer-menu";

test("hover previews, then a click pins even if the popover asks to close", () => {
  assert.equal(timerMenuAfter("closed", "trigger-hover", true), "preview");
  assert.equal(timerMenuAfter("preview", "trigger-hover", false), "closed");
  assert.equal(timerMenuAfter("preview", "trigger-press", false), "pinned");
  assert.equal(timerMenuAfter("pinned", "trigger-hover", false), "pinned");
  assert.equal(timerMenuAfter("pinned", "trigger-press", false), "closed");
});

test("tap, focus, Escape, outside press and the close button", () => {
  assert.equal(timerMenuAfter("closed", "trigger-press", true), "pinned");
  assert.equal(timerMenuAfter("closed", "trigger-focus", true), "preview");
  for (const reason of ["escape-key", "outside-press", "close-press", "focus-out"]) {
    assert.equal(timerMenuAfter("pinned", reason, false), "closed");
    assert.equal(timerMenuAfter("preview", reason, false), "closed");
  }
});
