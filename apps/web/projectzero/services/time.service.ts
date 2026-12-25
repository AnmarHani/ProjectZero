// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";

/** Time logged on a work item, by timer or by hand. Days are `2026-12-18`, moments ISO 8601 in UTC. */
export type TTimeEntry = {
  id: string;
  item_id: string;
  user_id: string;
  /** The day it started, where its person is. */
  entry_date: string;
  /** Zero until the timer is stopped. */
  minutes: number;
  note: string;
  /** Set for a timer, empty for time added by hand. */
  started_at: string | null;
  ended_at: string | null;
  paused_at: string | null;
  /** Completed pauses, excluding the current one. */
  paused_seconds: number;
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
  /** Of the time on a request, for whoever sets the hourly rate of its department. */
  cost: { amount: string; currency: string } | null;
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
export type TTimerEntry = TTimeEntry & { item: TItemBrief | null; can_stop: boolean };

export type TTimer = {
  timers: TTimerEntry[];
  running: TTimerEntry | null;
  asks: TTimerEntry[];
  /** The person may log time in some project, or has logged some: they have the tab "Time" of Your work. */
  can_log: boolean;
};

/** Time added by hand, or changed. */
export type TTimeInput = { entry_date: string; minutes: number; note: string };

/** On a weekly row, running means there is an open timer, paused or active. */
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

class TimeService extends PzApiService {
  item = (itemId: string) => this.call<TItemTime>("get", `/items/${itemId}/time/`);
  add = (itemId: string, input: TTimeInput) => this.call<TTimeEntry>("post", `/items/${itemId}/time/`, input);
  /** One open timer per task. Other tasks keep counting. */
  start = (itemId: string, note = "") =>
    this.call<{ entry: TTimeEntry; stopped: null }>("post", `/items/${itemId}/time/timer/`, { note });
  timer = () => this.call<TTimer>("get", "/time/timer/");
  pause = (entryId: string) => this.call<TTimeEntry>("post", "/time/timer/pause/", { entry_id: entryId });
  resume = (entryId: string) => this.call<TTimeEntry>("post", "/time/timer/resume/", { entry_id: entryId });
  stop = (entryId: string) => this.call<TTimeEntry>("post", "/time/timer/stop/", { entry_id: entryId });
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
  item: (userId: string, itemId: string) => `pz-time:item:${userId}:${itemId}`,
  timer: (userId: string) => `pz-time:timer:${userId}`,
  week: (userId: string, start: string) => `pz-time:week:${userId}:${start}`,
  lock: (projectId: string) => `pz-time:lock:${projectId}`,
};
