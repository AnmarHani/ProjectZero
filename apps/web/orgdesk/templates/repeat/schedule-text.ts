// SPDX-License-Identifier: AGPL-3.0-only

import { addDays, addMonths, addWeeks, addYears, format, parseISO } from "date-fns";
import { useTranslation } from "@plane/i18n";
import { useRepeatText } from "@/orgdesk/components/personal-tasks/repeat";
import { dayText } from "@/orgdesk/i18n/dates";
import type { TRepeat } from "@/orgdesk/services/personal-task.service";
import type { TSchedule } from "@/orgdesk/services/template.service";

/** The SWR key of a list of schedules, so that a change reads every list again. */
export const SCHEDULES = "od-schedules";
export const schedulesKey = (params: { project?: string; work_item?: string }) => [
  SCHEDULES,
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
  return (schedule: TSchedule) => {
    if (schedule.state === "ended") return t("od-templates:repeat.ended");
    const { repeat } = schedule;
    let how: string;
    if (repeat) {
      const words = often(repeat);
      how =
        repeat.unit === "month" && repeat.day
          ? t("od-templates:repeat.on_day", { how: words, day: repeat.day })
          : words;
    } else how = t("od-templates:repeat.after_done", { n: schedule.after_done_days ?? 0 });
    if (schedule.state === "paused") return t("od-templates:repeat.paused", { how });
    if (!schedule.next_start_on) return how;
    const date = dayText(dayOf(schedule.next_start_on).toISOString(), currentLocale);
    return t("od-templates:repeat.next", { how, date });
  };
}
