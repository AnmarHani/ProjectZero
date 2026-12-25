// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { momentAt, wallClock } from "../fields/time";
import { emptyDraft, withStart } from "./draft";
import type { TDraft } from "./draft";

/** Round up in the reader's time zone, using the selected calendar day if there is one. */
export function meetingDefaults(now: Date, zone: string, calendarDay?: string | null): TDraft {
  const minute = Number(wallClock(now, zone)[1].slice(-2));
  const rounded = new Date(Math.floor(now.getTime() / 60_000) * 60_000 + (30 - (minute % 30)) * 60_000);
  const [day, time] = wallClock(rounded, zone);
  const starts = calendarDay && calendarDay !== day ? momentAt(calendarDay, time, zone) : rounded.toISOString();
  const draft = emptyDraft();
  return { ...draft, ...withStart(draft, starts) };
}
