// SPDX-License-Identifier: AGPL-3.0-only

import { useAccess } from "@/projectzero/store/use-access";

/** Tells of a day, 0 being Sunday, whether a calendar shows it. Days off are hidden unless a person wants them. */
export function useShownDays(showDaysOff: boolean): (day: number) => boolean {
  const isKnown = Boolean(useAccess().me?.working_days?.length);
  const isWorked = useWorkedDays();
  return (day) => showDaysOff || !isKnown || isWorked(day);
}

/** Whether the organization works on a day of the week, counted from Sunday. Saturday and Sunday are off until it is known. */
export function useWorkedDays(): (day: number) => boolean {
  const { me } = useAccess();
  const worked = me?.working_days;
  // The server counts from Monday.
  return (day) => (worked?.length ? worked.includes((day + 6) % 7) : day !== 0 && day !== 6);
}

/** One column for each day that is shown. */
export const dayColumns = (count: number) => ({ gridTemplateColumns: `repeat(${count}, minmax(0, 1fr))` });
