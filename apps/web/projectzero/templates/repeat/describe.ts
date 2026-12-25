// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { parseISO } from "date-fns";
import type { TRepeat } from "@/projectzero/services/personal-task.service";
import type { TSchedule } from "@/projectzero/services/template.service";
import { dayText } from "../../i18n/dates";

type Rule = Pick<TSchedule, "repeat" | "after_done_days" | "state" | "next_start_on">;

/** Short months keep the original day for the following month. Dates are calendar days, not UTC instants. */
export function describe(
  schedule: Rule,
  locale: string,
  often: (repeat: TRepeat) => string,
  t: (key: string, params?: Record<string, unknown>) => string
) {
  if (schedule.state === "ended") return t("pz-templates:repeat.ended");
  const { repeat, after_done_days, next_start_on } = schedule;
  let how = repeat ? often(repeat) : t("pz-templates:repeat.after_done", { n: after_done_days ?? 0 });
  if (repeat?.unit === "month" && repeat.day)
    how = t(repeat.day > 28 ? "pz-templates:repeat.short_month" : "pz-templates:repeat.on_day", {
      how,
      day: repeat.day,
    });
  if (schedule.state === "paused") return t("pz-templates:repeat.paused", { how });
  if (!next_start_on) return how;
  const date = dayText(parseISO(next_start_on).toISOString(), locale);
  return t("pz-templates:repeat.next", { how, date });
}
