// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

/** Time logged on a work item, by timer or by hand. Days are `2026-12-18`, moments ISO 8601 in UTC. */
export type TTimeEntry = {
  id: string;
  item_id: string;
  user_id: string;
  /** The day it started, where its person is. */
  entry_date: string;
  /** 0 while a timer runs. */
  minutes: number;
  note: string;
  /** Set for a timer, empty for time added by hand. */
  started_at: string | null;
  ended_at: string | null;
  running: boolean;
  /** A timer that ran for 12 hours was stopped there, and its person is asked for the right time. */
  asks_time: boolean;
  can_change: boolean;
};

/** An item's time, as its Properties panel shows it. `entries` holds the newest 200; the total counts all. */
export type TItemTime = {
  /** The project's switch "Time tracking". */
  on: boolean;
  can_log: boolean;
  can_manage: boolean;
  /** Nothing on or before this day changes. */
  locked_until: string | null;
  total_minutes: number;
  count: number;
  entries: TTimeEntry[];
};

export type TItemBrief = {
  id: string;
  name: string;
  project_id: string;
  project_identifier: string;
  sequence_id: number;
};

/** A timer of the person, with its item. The item is null where the person can no longer open it. */
export type TTimerEntry = TTimeEntry & { item: TItemBrief | null };

export type TTimer = {
  running: TTimerEntry | null;
  asks: TTimerEntry[];
  /** The person may log time in some project, or has logged some: they have the tab "Time" of Your work. */
  can_log: boolean;
};

/** Time added by hand, or changed. */
export type TTimeInput = { entry_date: string; minutes: number; note: string };

export type TWeekRow = { item: TItemBrief | null; minutes: number[]; total: number; running: boolean };

/** The person's own time on seven days, by item. A row without an item sums items they can no longer open. */
export type TWeek = {
  start: string;
  days: string[];
  today: string;
  rows: TWeekRow[];
  totals: number[];
  total: number;
};

/** A project's locked period: nothing on or before `locked_until` is added, changed or deleted. */
export type TTimeLock = { locked_until: string | null; can_manage: boolean };

class TimeService extends OdApiService {
  item = (itemId: string) => this.call<TItemTime>("get", `/items/${itemId}/time/`);
  add = (itemId: string, input: TTimeInput) => this.call<TTimeEntry>("post", `/items/${itemId}/time/`, input);
  /** Starts a timer on the item. A timer that ran elsewhere is stopped first and comes back as `stopped`. */
  start = (itemId: string, note = "") =>
    this.call<{ entry: TTimeEntry; stopped: TTimeEntry | null }>("post", `/items/${itemId}/time/timer/`, { note });
  timer = () => this.call<TTimer>("get", "/time/timer/");
  /** Stops the person's running timer; a note given here replaces its note. */
  stop = (note?: string) => this.call<TTimeEntry>("post", "/time/timer/stop/", note === undefined ? {} : { note });
  change = (entryId: string, input: Partial<TTimeInput>) =>
    this.call<TTimeEntry>("patch", `/time/entries/${entryId}/`, input);
  remove = (entryId: string) => this.call<void>("delete", `/time/entries/${entryId}/`);
  /** The week that starts on `start`, or the person's current week. */
  week = (start?: string) => this.call<TWeek>("get", start ? `/time/week/?start=${start}` : "/time/week/");
  lock = (projectId: string) => this.call<TTimeLock>("get", `/projects/${projectId}/time/lock/`);
  setLock = (projectId: string, lockedUntil: string | null) =>
    this.call<TTimeLock>("put", `/projects/${projectId}/time/lock/`, { locked_until: lockedUntil });
}

export const timeService = new TimeService();

/** The keys under which the item's time and the person's timer are kept, so that one change can refresh the other. */
export const TIME_KEYS = {
  item: (itemId: string) => `od-time:item:${itemId}`,
  timer: "od-time:timer",
  week: (start: string) => `od-time:week:${start}`,
  lock: (projectId: string) => `od-time:lock:${projectId}`,
};
