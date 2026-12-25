/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Toggle } from "@makeplane/propel/components/toggle";
import { useTranslation } from "@plane/i18n";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
//hooks
// icons
// constants
import { getDate } from "@plane/utils";
import { MONTHS_LIST } from "@plane/constants";
import { useCalendarView } from "@/hooks/store/use-calendar-view";
import type { ICycleIssuesFilter } from "@/store/issue/cycle";
import type { IModuleIssuesFilter } from "@/store/issue/module";
import type { IProjectIssuesFilter } from "@/store/issue/project";
import type { IProjectViewIssuesFilter } from "@/store/issue/project-views";
// helpers

interface Props {
  issuesFilterStore: IProjectIssuesFilter | IModuleIssuesFilter | ICycleIssuesFilter | IProjectViewIssuesFilter;
}
export const CalendarMonthsDropdown = observer(function CalendarMonthsDropdown(props: Props) {
  const { issuesFilterStore } = props;
  const { t, currentLocale } = useTranslation(); // PROJECTZERO-PATCH(W38)

  const issueCalendarView = useCalendarView();

  const calendarLayout = issuesFilterStore.issueFilters?.displayFilters?.calendar?.layout ?? "month";

  const { activeMonthDate } = issueCalendarView.calendarFilters;

  // PROJECTZERO-PATCH(W38) begin
  const heading = new Intl.DateTimeFormat(currentLocale, { month: "long", year: "numeric", numberingSystem: "latn" });
  const getWeekLayoutHeader = (): string => {
    const allDaysOfActiveWeek = issueCalendarView.allDaysOfActiveWeek;

    if (!allDaysOfActiveWeek) return t("common.week");

    const daysList = Object.keys(allDaysOfActiveWeek);

    const firstDay = getDate(daysList[0]);
    const lastDay = getDate(daysList[daysList.length - 1]);

    if (!firstDay || !lastDay) return t("common.week");

    return heading.formatRange(firstDay, lastDay);
  };
  // PROJECTZERO-PATCH(W38) end

  const handleDateChange = (date: Date) => {
    issueCalendarView.updateCalendarFilters({
      activeMonthDate: date,
    });
  };

  return (
    <Popover>
      <PopoverTrigger
        disabled={calendarLayout === "week"}
        render={
          <button
            type="button"
            className="rounded-xs text-h5-semibold outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
          >
            {/* PROJECTZERO-PATCH(W38) */}
            {calendarLayout === "month" ? heading.format(activeMonthDate) : getWeekLayoutHeader()}
          </button>
        }
      />
      <PopoverContent variant="rich" side="bottom" align="start" collisionPadding={12}>
        <div className="w-72 max-w-[90vw] divide-y divide-subtle-1">
          <div className="flex items-center justify-between gap-2 pb-3">
            <IconButton
              variant="ghost"
              size="xs"
              aria-label={`${t("prev")} ${activeMonthDate.getFullYear() - 1}`}
              icon={<ChevronLeftOutline height={14} width={14} className="pz-mirror-inline" />} // PROJECTZERO-PATCH(W92)
              onClick={() => {
                const previousYear = new Date(activeMonthDate.getFullYear() - 1, activeMonthDate.getMonth(), 1);
                handleDateChange(previousYear);
              }}
            />
            <span className="text-caption-sm-regular">{activeMonthDate.getFullYear()}</span>
            <IconButton
              variant="ghost"
              size="xs"
              aria-label={`${t("next")} ${activeMonthDate.getFullYear() + 1}`}
              icon={<ChevronRightOutline height={14} width={14} className="pz-mirror-inline" />} // PROJECTZERO-PATCH(W92)
              onClick={() => {
                const nextYear = new Date(activeMonthDate.getFullYear() + 1, activeMonthDate.getMonth(), 1);
                handleDateChange(nextYear);
              }}
            />
          </div>
          <div className="grid grid-cols-3 items-stretch justify-items-stretch gap-2 pt-3">
            {Object.values(MONTHS_LIST).map((month, index) => (
              <Toggle
                key={month.shortTitle}
                size="xs"
                // PROJECTZERO-PATCH(W38)
                label={new Date(activeMonthDate.getFullYear(), index, 1).toLocaleDateString(currentLocale, {
                  month: "short",
                })}
                aria-label={heading.format(new Date(activeMonthDate.getFullYear(), index, 1))}
                pressed={activeMonthDate.getMonth() === index}
                onClick={() => {
                  const newDate = new Date(activeMonthDate.getFullYear(), index, 1);
                  handleDateChange(newDate);
                }}
              />
            ))}
          </div>
        </div>
      </PopoverContent>
    </Popover>
  );
});
