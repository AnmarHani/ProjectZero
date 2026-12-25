// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { watchSettled } from "./settled";

test("a click counts only after a second in sight and in focus, and again after each time away", () => {
  mock.timers.enable({ apis: ["setTimeout"] });
  const state = { visibilityState: "visible", focused: true };
  const document = Object.assign(new EventTarget(), {
    hasFocus: () => state.focused,
  });
  Object.defineProperty(document, "visibilityState", { get: () => state.visibilityState });
  const page = Object.assign(new EventTarget(), {
    document,
    setTimeout: (run: () => void, after: number) => setTimeout(run, after),
    clearTimeout: (timer: NodeJS.Timeout) => clearTimeout(timer),
  });
  let isSettled = false;
  const stop = watchSettled(page as unknown as Window, (next) => {
    isSettled = next;
  });

  mock.timers.tick(999);
  assert.equal(isSettled, false);
  mock.timers.tick(1);
  assert.equal(isSettled, true);

  state.focused = false;
  page.dispatchEvent(new Event("blur"));
  mock.timers.tick(5000);
  assert.equal(isSettled, false);
  state.focused = true;
  page.dispatchEvent(new Event("focus"));
  mock.timers.tick(999);
  assert.equal(isSettled, false);
  mock.timers.tick(1);
  assert.equal(isSettled, true);

  state.visibilityState = "hidden";
  document.dispatchEvent(new Event("visibilitychange"));
  assert.equal(isSettled, false);
  stop();
});
