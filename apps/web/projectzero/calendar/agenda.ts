// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { sortBy } from "lodash-es";
import { calendarMonth } from "../dashboards/widget-data";
import { momentAt } from "../fields/time";
import type { CalendarData, MeetingRow, Person } from "./calendar.service";

export const roles = ["all", "hosting", "attending", "shared"] as const;
export type Role = (typeof roles)[number];

export function monthRange(month: string, locale: string, zone: string, firstDay: number) {
  const grid = calendarMonth(`${month}-01`, locale);
  const midnight = (day: string) => new Date(momentAt(day, "00:00", zone)).toISOString();
  const start = midnight(grid.days[0].key);
  const end = midnight(`${grid.next}-01`);
  return {
    ...grid,
    start,
    end,
    offset: (grid.start - firstDay + 7) % 7,
    weekdays: [...grid.weekdays.slice(firstDay), ...grid.weekdays.slice(0, firstDay)],
    days: grid.days.map(({ key, name }) => ({ key, name, start: midnight(key) })),
  };
}
export type Month = ReturnType<typeof monthRange>;

export function peopleFor(data: CalendarData, role: Role) {
  const people = new Map<string, Person>();
  for (const person of data.shared_by) people.set(person.id, person);
  if (role !== "shared") {
    for (const row of data.results) {
      for (const person of [row.host, ...row.attendees]) {
        if (person?.id) people.set(person.id, { id: person.id, name: person.name });
      }
    }
  }
  return Array.from(people.values());
}

export function filterMeetings(data: CalendarData, role: Role, query: string, person: string | null) {
  const words = query.trim().toLowerCase().split(/\s+/);
  const owners = new Map(data.shared_by.map((p) => [p.id, p.name]));
  const matches = data.results.filter((row) => {
    if (role === "shared" && !row.shared_by.some((id) => owners.has(id) && (!person || id === person))) return false;
    if ((role === "hosting" || role === "attending") && !row[role]) return false;
    const people = [row.host, ...row.attendees];
    if (role !== "shared" && person && !row.shared_by.includes(person) && !people.some((p) => p?.id === person))
      return false;
    const text = [
      row.title,
      row.place,
      row.item_key,
      ...people.map((p) => p?.name),
      ...row.shared_by.map((id) => owners.get(id)),
    ]
      .join(" ")
      .toLowerCase();
    return words.every((word) => text.includes(word));
  });
  return sortBy(matches, (row) => Date.parse(row.starts_at));
}

function scheduledMinutes(row: MeetingRow, start: number, end: number) {
  if (row.cancelled) return 0;
  const overlap = Math.min(end, Date.parse(row.ends_at)) - Math.max(start, Date.parse(row.starts_at));
  return overlap > 0 ? overlap / 60000 : 0;
}

/** Each appointment belongs to every direct owner named on it. Keep these totals independent of meeting filters. */
export function sharedCalendars(month: Month, data: CalendarData) {
  const start = Date.parse(month.start);
  const end = Date.parse(month.end);
  const owners = new Map(
    data.shared_by.map(({ id, name }) => [id, { id, name, minutes: 0, openTasks: data.open_tasks?.[id] }])
  );
  for (const row of data.results) {
    const minutes = scheduledMinutes(row, start, end);
    for (const id of new Set(row.shared_by)) {
      const owner = owners.get(id);
      if (owner) owner.minutes += minutes;
    }
  }
  return Array.from(owners.values());
}

// A meeting crossing midnight occupies both days. Only its portion inside each day counts toward scheduled time.
export function schedule(month: Month, rows: MeetingRow[]) {
  return month.days.map((day, index) => {
    const start = Date.parse(day.start);
    const end = Date.parse(month.days[index + 1]?.start ?? month.end);
    const meetings = rows.filter((row) => Date.parse(row.starts_at) < end && Date.parse(row.ends_at) > start);
    const minutes = meetings.reduce((sum, row) => sum + scheduledMinutes(row, start, end), 0);
    return { ...day, end, meetings, minutes };
  });
}
export type Day = ReturnType<typeof schedule>[number];
