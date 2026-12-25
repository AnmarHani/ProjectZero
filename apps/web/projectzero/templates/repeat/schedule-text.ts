// SPDX-License-Identifier: AGPL-3.0-only

import { addDays, addMonths, addWeeks, addYears, format, parseISO } from "date-fns";
import { useTranslation } from "@plane/i18n";
import { useRepeatText } from "@/projectzero/components/personal-tasks/repeat";
import { describe } from "./describe";
import type { TRepeat } from "@/projectzero/services/personal-task.service";
import type { TSchedule } from "@/projectzero/services/template.service";

/** The SWR key of a list of schedules, so that a change reads every list again. */
export const SCHEDULES = "pz-schedules";
export const schedulesKey = (params: { project?: string; work_item?: string }, viewer: string, locale: string) => [
  SCHEDULES,
  viewer,
  locale,
  params.project ?? "",
  params.work_item ?? "",
];
export const isSchedulesKey = (key: unknown) => Array.isArray(key) && key[0] === SCHEDULES;

/** A day as the server writes it, `YYYY-MM-DD`, read on the reader's own calendar. */
export const dayOf = (day: string) => parseISO(day);
export const payloadDay = (day: Date) => format(day, "yyyy-MM-dd");

/** The first start after `base` that the rule gives, and never before today. */
export function firstStart(base: string | null, rule: TRepeat, today: Date): string {
  const from = base ? dayOf(base) : today;
  const step = { day: addDays, week: addWeeks, month: addMonths, year: addYears }[rule.unit];
  const next = step(from, rule.every);
  return payloadDay(next < today ? today : next);
}

/** "Every month on day 5, next on Tue, Jan 5", "2 days after the last one is finished", "Paused". */
export function useScheduleText() {
  const { t, currentLocale } = useTranslation();
  const often = useRepeatText();
  return (schedule: TSchedule) => describe(schedule, currentLocale, often, t);
}
