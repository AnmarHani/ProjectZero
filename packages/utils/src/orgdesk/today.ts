// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Which day it is for the person who is signed in (TK-405). Plane marks a due date as overdue by the device's calendar,
 * while Your work and the server go by the person's own time zone. The app tells this module the time zone once the
 * person is loaded and whenever they change it, and Plane's marks ask here.
 */
let personTimeZone: string | undefined;

const DAY: Intl.DateTimeFormatOptions = { year: "numeric", month: "numeric", day: "numeric" };

/** Called by the user store. Nothing, or an empty name, goes back to the device's calendar. */
export function setPersonTimeZone(timeZone: string | null | undefined): void {
  personTimeZone = timeZone || undefined;
}

/**
 * Today in the person's time zone, as midnight of that day on the device, which is what Plane compares a due date
 * with. Without a time zone, or with one that the browser does not know, the device's today.
 */
export function personToday(now: Date = new Date()): Date {
  if (personTimeZone) {
    try {
      const parts = Object.fromEntries(
        new Intl.DateTimeFormat("en-CA", { ...DAY, timeZone: personTimeZone })
          .formatToParts(now)
          .map(({ type, value }) => [type, value])
      );
      return new Date(Number(parts.year), Number(parts.month) - 1, Number(parts.day));
    } catch {
      // RangeError: a time zone that this browser does not know.
    }
  }
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}
