// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TCardSpec } from "../types";
import { calendarMonth } from "../widget-data";

type Props = {
  firstDay?: string;
  from: string;
  source?: TCardSpec["source"];
  counts: Record<string, number>;
  onMonth?: (month: string) => void;
  onDay?: (day: { key: string; name: string }) => void;
};

export function CalendarBody({ firstDay, from, counts, onMonth, onDay, source }: Props) {
  const { t, currentLocale } = useTranslation();
  const month = calendarMonth(from, currentLocale);
  return (
    <div className="vertical-scrollbar flex size-full flex-col gap-2 overflow-auto">
      <div className="flex items-center justify-between gap-2">
        <IconButton
          size="sm"
          variant="ghost"
          aria-label={t("pz-dashboards:widgets.previous")}
          disabled={!onMonth || (!!firstDay && month.previous < firstDay.slice(0, 7))}
          icon={<ChevronLeftOutline className="size-4 rtl:-scale-x-100" />}
          onClick={() => onMonth?.(month.previous)}
        />
        <span aria-live="polite" className="text-body-sm-medium text-primary">
          {month.label}
        </span>
        <IconButton
          size="sm"
          variant="ghost"
          aria-label={t("pz-dashboards:widgets.next")}
          disabled={!onMonth}
          icon={<ChevronRightOutline className="size-4 rtl:-scale-x-100" />}
          onClick={() => onMonth?.(month.next)}
        />
      </div>
      <div className="grid min-w-64 flex-1 grid-cols-7 gap-1 text-center text-body-xs-regular tabular-nums">
        {month.weekdays.map((name) => (
          <span key={name} className="truncate text-tertiary">
            {name}
          </span>
        ))}
        {month.days.map((day, index) => {
          const count = counts[day.key] ?? 0;
          const unavailable = firstDay && day.key < firstDay;
          return (
            <button
              type="button"
              key={day.key}
              style={index === 0 ? { gridColumnStart: month.start + 1 } : undefined}
              disabled={!count || !onDay}
              onClick={() => onDay?.(day)}
              aria-label={t(
                unavailable
                  ? "pz-dashboards:widgets.no_history"
                  : source === "cycle_history"
                    ? "pz-dashboards:widgets.cycle_day"
                    : source === "status_history"
                      ? "pz-dashboards:widgets.status_day"
                      : source === "meetings"
                        ? "pz-dashboards:widgets.meeting_day"
                        : source === "approval_steps"
                          ? "pz-dashboards:widgets.approval_step_day"
                          : source === "pending_approvals"
                            ? "pz-dashboards:widgets.approval_day"
                            : source === "time_entries"
                              ? "pz-dashboards:widgets.entry_day"
                              : "pz-dashboards:widgets.day",
                { date: day.name, total: count }
              )}
              className="flex min-h-11 flex-col items-center justify-center rounded-md border border-subtle text-primary focus-visible:ring-2 focus-visible:ring-accent-strong enabled:cursor-pointer enabled:bg-accent-subtle enabled:hover:border-accent-strong"
            >
              <span>{index + 1}</span>
              <span className="max-w-full truncate font-medium text-accent-primary">
                {unavailable ? "-" : count || ""}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
