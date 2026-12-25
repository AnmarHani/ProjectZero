// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useLayoutEffect, useRef } from "react";

const toggle = 'button[aria-controls="main-sidebar"]';

// Chromium can keep focus inside an inert sidebar until after the next animation frame.
export function restoreSidebarFocus(sidebar: HTMLElement) {
  const { ownerDocument } = sidebar;
  const active = ownerDocument.activeElement;
  if (sidebar.inert && (active === ownerDocument.body || sidebar.contains(active))) {
    ownerDocument.querySelector<HTMLButtonElement>(`#main-sidebar ~ main ${toggle}`)?.focus({ preventScroll: true });
  }
}

/** The header's toggle unmounts on opening, so move focus into the overlay and restore it on dismissal. */
export function usePhoneSidebar(
  pathname: string,
  collapsed: boolean | undefined,
  setCollapsed: (collapsed: boolean) => void
) {
  const previous = useRef(pathname);
  useLayoutEffect(() => {
    if (previous.current !== pathname && window.innerWidth < 768) setCollapsed(true);
    previous.current = pathname;
  }, [pathname, setCollapsed]);

  useLayoutEffect(() => {
    const sidebar = document.getElementById("main-sidebar");
    if (!sidebar || collapsed !== false || window.innerWidth >= 768) return;
    const close = sidebar.querySelector<HTMLButtonElement>(toggle);
    close?.focus({ preventScroll: true });

    const dismiss = (event: KeyboardEvent) => {
      if (window.innerWidth < 768 && event.key === "Escape" && !event.defaultPrevented) {
        event.preventDefault();
        setCollapsed(true);
      }
    };
    const leave = (event: FocusEvent) => {
      const next = event.relatedTarget;
      if (
        window.innerWidth < 768 &&
        next instanceof Element &&
        !sidebar.contains(next) &&
        !next.closest("[data-base-ui-portal]")
      ) {
        setCollapsed(true);
      }
    };
    sidebar.addEventListener("keydown", dismiss);
    sidebar.addEventListener("focusout", leave);
    return () => {
      sidebar.removeEventListener("keydown", dismiss);
      sidebar.removeEventListener("focusout", leave);
      if (window.innerWidth < 768) {
        requestAnimationFrame(() => restoreSidebarFocus(sidebar));
      }
    };
  }, [collapsed, setCollapsed]);
}
