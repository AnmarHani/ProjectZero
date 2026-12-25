// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { momentAt, wallClock } from "../fields/time";
import { isWebAddress } from "../meetings/web-address";
import type { MeetingRow } from "./calendar.service";

export function localInput(timestamp: string, zone: string) {
  return wallClock(new Date(timestamp), zone).join("T");
}

// Reject nonexistent wall-clock times during the spring transition. Keep the original offset when editing a repeated hour.
export function instant(value: string, zone: string, original?: string) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value) || Number.isNaN(Date.parse(value + "Z"))) return null;
  if (original && localInput(original, zone) === value) return original;
  const [day, time] = value.split("T");
  const result = momentAt(day, time, zone);
  return localInput(result, zone) === value ? result : null;
}

export function defaultStart(day: string, zone: string, now: Date) {
  const [today, clock] = wallClock(now, zone);
  if (today !== day || clock < "09:00") return day + "T09:00";
  const minutes = Number(clock.slice(-2));
  return localInput(new Date(now.getTime() + (30 - (minutes % 30)) * 60000).toISOString(), zone);
}

export function shiftEnd(before: string, end: string, next: string, zone: string) {
  const from = instant(before, zone);
  const to = instant(end, zone);
  const start = instant(next, zone);
  if (!start) return end;
  const duration = from && to && Date.parse(to) > Date.parse(from) ? Date.parse(to) - Date.parse(from) : 1800000;
  return localInput(new Date(Date.parse(start) + duration).toISOString(), zone);
}

export function validLink(url: string) {
  return !url || (isWebAddress(url) && URL.canParse(url));
}

export function editable(row: MeetingRow) {
  return row.can_edit && row.hosting && row.source === "manual" && !row.item_key;
}
