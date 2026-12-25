// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useState } from "react";

/** Whether the page fills the screen, for a wall display or a meeting. Escape leaves it. */
export function useFullScreen(): [boolean, (isFull: boolean) => void] {
  const [isFull, setIsFull] = useState(false);
  useEffect(() => {
    if (!isFull) return;
    const leave = () => {
      if (!document.fullscreenElement) setIsFull(false);
    };
    document.addEventListener("fullscreenchange", leave);
    return () => document.removeEventListener("fullscreenchange", leave);
  }, [isFull]);
  const set = useCallback((next: boolean) => {
    setIsFull(next);
    // Some browsers refuse, such as those of phones. The page then still fills the window.
    if (next) document.documentElement.requestFullscreen?.().catch(() => undefined);
    else if (document.fullscreenElement) void document.exitFullscreen();
  }, []);
  return [isFull, set];
}
