// SPDX-License-Identifier: AGPL-3.0-only

import type { TBy, TPlan, TTask } from "./workload.service";

const DAY = 24 * 60 * 60 * 1000;
const at = (day: string) => new Date(`${day}T00:00:00Z`).getTime();
export const addDays = (day: string, days: number) => new Date(at(day) + days * DAY).toISOString().slice(0, 10);

/** How many days stand in one column. */
export const COLUMN: Record<TBy, number> = { day: 1, week: 7 };

export const planOf = (task: TTask): TPlan => ({
  assignee_ids: task.assignees,
  start_date: task.start_date,
  target_date: task.target_date,
});

/** The person that has the work in place of the one that had it. The others keep it. */
export const handedOver = (assignees: string[], from: string, to: string) => [
  ...new Set(assignees.map((id) => (id === from ? to : id))),
];

type TPlace = { person: string; date: string };

/**
 * What becomes of a work item that is dragged from one cell to another: the other person has it, and all of it moves
 * by the days between the two. Work without a start, and late work, counts from today, so it moves from there.
 */
export const dropped = (task: TTask, from: TPlace, to: TPlace, today: string): TPlan => {
  const plan = { ...planOf(task), assignee_ids: handedOver(task.assignees, from.person, to.person) };
  const days = (at(to.date) - at(from.date)) / DAY;
  if (!days || !plan.target_date) return plan;
  const later = (day: string | null) => addDays(day && day > today ? day : today, days);
  const start = later(plan.start_date);
  const due = later(plan.target_date);
  return {
    ...plan,
    start_date: start > today ? start : plan.start_date && today,
    target_date: due > today ? due : today,
  };
};

const formats = (locale: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat(locale, { ...options, timeZone: "UTC", calendar: "gregory", numberingSystem: "latn" });

export const dayLabel = (day: string, locale: string, weekday?: "short" | "long") =>
  formats(locale, { weekday, day: "numeric", month: weekday === "long" ? "long" : "short" }).format(at(day));

export const periodLabel = (from: string, to: string, locale: string) =>
  formats(locale, { day: "numeric", month: "short", year: "numeric" }).formatRange(at(from), at(to));

/** Hours with one decimal at most. */
export const hoursText = (minutes: number, locale: string) =>
  new Intl.NumberFormat(locale, { maximumFractionDigits: 1, numberingSystem: "latn" }).format(minutes / 60);
