// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { MeetingRow } from "../calendar/calendar.service";
import { momentAt, nextDay, wallClock } from "../fields/time";

export type ScheduledRequest = {
  id: string;
  title: string;
  number: string;
  start_date: string | null;
  target_date: string | null;
  opened_at: string;
};
export type AssignmentPage = { meetings: MeetingRow[]; requests: ScheduledRequest[]; has_more: boolean };
export type AssignmentDay = { meetings: MeetingRow[]; requests: ScheduledRequest[] };

export const assignmentRange = (first: string, last: string, zone: string) => ({
  start: new Date(momentAt(first, "00:00", zone)).toISOString(),
  end: new Date(momentAt(nextDay(last), "00:00", zone)).toISOString(),
});

export function assignmentDays(data: AssignmentDay, first: string, last: string, zone: string) {
  const byDay = new Map<string, AssignmentDay>();
  const day = (key: string) => {
    const value = byDay.get(key) ?? { meetings: [], requests: [] };
    byDay.set(key, value);
    return value;
  };
  for (const row of data.meetings) {
    if (row.cancelled) continue;
    const start = wallClock(new Date(row.starts_at), zone)[0];
    const end = wallClock(new Date(Date.parse(row.ends_at) - 1), zone)[0];
    for (let key = start < first ? first : start; key <= end && key <= last; key = nextDay(key)) {
      day(key).meetings.push(row);
    }
  }
  for (const row of data.requests) {
    const key = row.target_date || row.start_date || wallClock(new Date(row.opened_at), zone)[0];
    if (first <= key && key <= last) day(key).requests.push(row);
  }
  return byDay;
}

export async function collectAssignments(fetchPage: (page: number) => Promise<AssignmentPage>): Promise<AssignmentDay> {
  const meetings = new Map<string, MeetingRow>();
  const requests = new Map<string, ScheduledRequest>();
  for (let page = 1; ; page += 1) {
    // Each cursor depends on the previous page and the current visibility check.
    // eslint-disable-next-line no-await-in-loop
    const next = await fetchPage(page);
    for (const row of next.meetings) meetings.set(row.id, row);
    for (const row of next.requests) requests.set(row.id, row);
    if (!next.has_more) return { meetings: Array.from(meetings.values()), requests: Array.from(requests.values()) };
  }
}
