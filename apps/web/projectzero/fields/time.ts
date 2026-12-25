// SPDX-License-Identifier: AGPL-3.0-only

const partsIn = (moment: Date, timeZone: string, options: Intl.DateTimeFormatOptions) =>
  Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", { timeZone, ...options })
      .formatToParts(moment)
      .map(({ type, value }) => [type, value])
  ) as Record<Intl.DateTimeFormatPartTypes, string>;

/** What the calendar and the clock show at this moment in a time zone: `["2027-01-31", "09:30"]`. */
export const wallClock = (moment: Date, timeZone: string): [day: string, time: string] => {
  const { year, month, day, hour, minute } = partsIn(moment, timeZone, {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  return [`${year}-${month}-${day}`, `${hour}:${minute}`];
};

const offsetAt = (moment: Date, timeZone: string) =>
  partsIn(moment, timeZone, { timeZoneName: "longOffset" }).timeZoneName.replace("GMT", "") || "+00:00";

/** The moment at which the clock of a time zone shows this: `2027-01-31T09:30:00+03:00`. */
export const momentAt = (day: string, time: string, timeZone: string): string => {
  const wall = `${day}T${time}:00`;
  // The offset is first taken at the same hour in UTC. Near a change of the clock the second look puts it right.
  const guess = new Date(wall + offsetAt(new Date(`${wall}Z`), timeZone));
  return wall + offsetAt(guess, timeZone);
};

/** A time as people type it, such as "9", "9:17", "917" or "9:17 pm", as `09:17`. */
export const timeFrom = (typed: string): string | null => {
  const [, hours, minutes = "00", half] = /^(\d{1,2}?):?(\d\d)?\s*([ap]m|[صم])?$/i.exec(typed.trim()) ?? [];
  if (!hours) return null;
  const isAfternoon = /^(pm|م)$/i.test(half ?? "");
  const hour = half ? (Number(hours) % 12) + (isAfternoon ? 12 : 0) : Number(hours);
  if (hour > 23 || Number(minutes) > 59 || (half && Number(hours) > 12)) return null;
  return `${String(hour).padStart(2, "0")}:${minutes}`;
};

export const nextDay = (key: string) => {
  const date = new Date(key + "T00:00:00Z");
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
};
