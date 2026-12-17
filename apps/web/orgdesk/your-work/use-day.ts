// SPDX-License-Identifier: AGPL-3.0-only

import { useUser } from "@/hooks/store/user";
import { wallClock } from "@/orgdesk/fields/time";

/** Which day it is in the person's own time zone, whatever the device says, as `YYYY-MM-DD`. To be used in an observer. */
export function useDay(): string {
  const { data: currentUser } = useUser();
  return wallClock(new Date(), currentUser?.user_timezone ?? "UTC")[0];
}
