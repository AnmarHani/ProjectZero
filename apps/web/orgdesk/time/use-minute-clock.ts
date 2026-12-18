// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";

/** The time now, renewed every 15 seconds while a timer runs, so that its minutes count up on screen. */
export function useMinuteClock(running: boolean) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    setNow(Date.now());
    const clock = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(clock);
  }, [running]);
  return now;
}
