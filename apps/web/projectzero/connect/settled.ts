// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";

const LONG_ENOUGH = 1000;

/** Tells when the page has been in sight and in focus for a second, and at once when it no longer is. */
export function watchSettled(page: Window, tell: (isSettled: boolean) => void): () => void {
  let timer: number | undefined;
  const look = () => {
    page.clearTimeout(timer);
    tell(false);
    if (page.document.visibilityState === "visible" && page.document.hasFocus())
      timer = page.setTimeout(() => tell(true), LONG_ENOUGH);
  };
  page.addEventListener("focus", look);
  page.addEventListener("blur", look);
  page.document.addEventListener("visibilitychange", look);
  look();
  return () => {
    page.clearTimeout(timer);
    page.removeEventListener("focus", look);
    page.removeEventListener("blur", look);
    page.document.removeEventListener("visibilitychange", look);
  };
}

/** Another website can have this page appear under the second click of a double-click. Nobody reads that fast. */
export function useSettled(): boolean {
  const [isSettled, setIsSettled] = useState(false);
  useEffect(() => watchSettled(window, setIsSettled), []);
  return isSettled;
}
