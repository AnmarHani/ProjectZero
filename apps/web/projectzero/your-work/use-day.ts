// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useReducer } from "react";
import { useUser } from "@/hooks/store/user";
import { momentAt, nextDay, wallClock } from "@/projectzero/fields/time";

/** Which day it is in the person's own time zone, whatever the device says, as `YYYY-MM-DD`. To be used in an observer. */
export function useDay(): string {
  const { data: currentUser } = useUser();
  const timeZone = currentUser?.user_timezone || "UTC";
  const day = wallClock(new Date(), timeZone)[0];
  const [, refresh] = useReducer((count: number) => count + 1, 0);

  useEffect(() => {
    // Schedule the next local midnight. A daylight-saving change can make a day shorter or longer.
    const midnight = Date.parse(momentAt(nextDay(day), "00:00", timeZone));
    const timer = window.setTimeout(refresh, Math.max(1000, midnight - Date.now()));
    return () => window.clearTimeout(timer);
  }, [day, timeZone]);
  return day;
}
