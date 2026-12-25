// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";

/** Only tick while needed. A seconds display can ask for a shorter interval. */
export function useMinuteClock(running: boolean, interval = 15_000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    setNow(Date.now());
    const clock = setInterval(() => setNow(Date.now()), interval);
    return () => clearInterval(clock);
  }, [running, interval]);
  return now;
}
