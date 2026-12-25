// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { restoreSidebarFocus } from "./use-phone-sidebar";
import { ThemeStore } from "@/store/theme.store";

test("a fresh phone session starts closed and opening the sidebar leaves the desktop preference alone", (t) => {
  const saved = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  const client = Object.getOwnPropertyDescriptor(globalThis, "window");
  Object.defineProperty(globalThis, "window", { configurable: true, value: { innerWidth: 390 } });
  let stored: string | null = null;
  const writes = t.mock.fn((_key: string, value: string) => {
    stored = value;
  });
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: { setItem: writes, getItem: () => stored },
  });
  t.after(() => {
    if (client) Object.defineProperty(globalThis, "window", client);
    else Reflect.deleteProperty(globalThis, "window");
    if (saved) Object.defineProperty(globalThis, "localStorage", saved);
    else Reflect.deleteProperty(globalThis, "localStorage");
  });
  const theme = new ThemeStore();
  assert.equal(theme.sidebarCollapsed, true);
  theme.setSidebarViewport(true);
  assert.equal(theme.sidebarCollapsed, true);
  theme.toggleSidebar();
  assert.equal(theme.sidebarCollapsed, false);
  theme.toggleSidebar(true);
  theme.toggleSidebar(true);
  assert.equal(theme.sidebarCollapsed, true);
  assert.equal(writes.mock.callCount(), 0);
  theme.setSidebarViewport(false);
  assert.equal(theme.sidebarCollapsed, false);
  theme.toggleSidebar();
  assert.deepEqual(writes.mock.calls[0].arguments, ["app_sidebar_collapsed", "true"]);
  theme.setSidebarViewport(true);
  theme.toggleSidebar(false);
  theme.setSidebarViewport(false);
  assert.equal(theme.sidebarCollapsed, true);
  theme.toggleSidebar(false);
  theme.setSidebarViewport(true);
  assert.equal(theme.sidebarCollapsed, true);
  theme.setSidebarViewport(false);
  assert.equal(theme.sidebarCollapsed, false);
});

test("Escape restores the header before or after Chromium blurs the inert panel, preserving outside focus", (t) => {
  const focus = t.mock.fn();
  const close = {};
  const body = {};
  const ownerDocument = {
    activeElement: close,
    body,
    querySelector: (selector: string) =>
      selector === '#main-sidebar ~ main button[aria-controls="main-sidebar"]' ? { focus } : null,
  };
  const sidebar = {
    inert: true,
    ownerDocument,
    contains: (element: unknown) => element === close,
  } as unknown as HTMLElement;
  restoreSidebarFocus(sidebar);
  assert.equal(focus.mock.callCount(), 1);
  ownerDocument.activeElement = body;
  restoreSidebarFocus(sidebar);
  assert.equal(focus.mock.callCount(), 2);
  ownerDocument.activeElement = {};
  restoreSidebarFocus(sidebar);
  assert.equal(focus.mock.callCount(), 2);
  sidebar.inert = false;
  ownerDocument.activeElement = close;
  restoreSidebarFocus(sidebar);
  assert.equal(focus.mock.callCount(), 2);
});
