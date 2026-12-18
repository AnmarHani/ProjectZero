// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { TIME_KEYS, timeService } from "@/orgdesk/services/time.service";
import type { TWeekRow } from "@/orgdesk/services/time.service";
import { durationKey } from "./duration";
import { useMinuteClock } from "./use-minute-clock";
import { clockOf, dayHead, shiftWeek, weekLabel, withRunning } from "./week";

/**
 * The tab "Time" of Your work (FR-25.3): the person's own time in one week, one row for each work item and one
 * column for each day. Time is logged on the work item; this tab only shows it.
 */
export const TimeWeekTab = observer(function TimeWeekTab({ workspaceSlug }: { workspaceSlug: string }) {
  const { t, currentLocale } = useTranslation();
  // Empty for the person's current week, which the server knows from their time zone and first day of the week.
  const [start, setStart] = useState("");
  const read = useSWR(TIME_KEYS.week(start || "current"), () => timeService.week(start || undefined), {
    keepPreviousData: true,
  });
  const timer = useSWR(TIME_KEYS.timer, () => timeService.timer(), { shouldRetryOnError: false });
  const now = useMinuteClock(!!timer.data?.running);

  if (!read.data)
    return read.error ? (
      <div className="p-page-x">
        <CouldNotLoad title={t("od-time:week.not_loaded")} retry={() => read.mutate()} />
      </div>
    ) : null;

  const week = withRunning(read.data, timer.data, now);
  const isThisWeek = week.days.includes(week.today);
  const move = (weeks: number) => setStart(shiftWeek(week.start, weeks));
  const heads = week.days.map((day) => dayHead(day, currentLocale));
  const say = (minutes: number) => t(...durationKey(minutes));

  return (
    <div className="vertical-scrollbar scrollbar-lg flex size-full flex-col gap-4 overflow-y-auto px-page-x py-5">
      <div className="flex flex-wrap items-center gap-2">
        {/* Back and forth follow the reading direction, so the arrows turn in Arabic. */}
        <IconButton
          variant="secondary"
          size="sm"
          icon={<ChevronLeftOutline className="size-4 rtl:-scale-x-100" />}
          aria-label={t("od-time:week.earlier")}
          onClick={() => move(-1)}
        />
        <IconButton
          variant="secondary"
          size="sm"
          icon={<ChevronRightOutline className="size-4 rtl:-scale-x-100" />}
          aria-label={t("od-time:week.later")}
          onClick={() => move(1)}
        />
        <h2 className="text-h5-medium text-primary" aria-live="polite">
          {weekLabel(week.days, currentLocale)}
        </h2>
        {!isThisWeek && (
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("od-time:week.this_week")}
            onClick={() => setStart("")}
          />
        )}
        <span className="ms-auto text-body-sm-medium text-secondary">
          {t("od-time:week.total", { time: say(week.total) })}
        </span>
      </div>

      {week.rows.length === 0 ? (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t("od-time:week.empty")}
          description={t("od-time:week.empty_text")}
        />
      ) : (
        <div className="horizontal-scrollbar scrollbar-sm overflow-x-auto rounded-md border border-subtle">
          <table className="w-full min-w-[720px] border-collapse text-body-xs-regular">
            <caption className="sr-only">
              {t("od-time:week.caption", { week: weekLabel(week.days, currentLocale) })}
            </caption>
            <thead>
              <tr className="border-b border-subtle bg-layer-1 text-tertiary">
                <th scope="col" className="sticky start-0 bg-layer-1 px-3 py-2 text-start text-body-xs-medium">
                  {t("od-time:week.item")}
                </th>
                {week.days.map((day, index) => (
                  <th
                    key={day}
                    scope="col"
                    aria-current={day === week.today ? "date" : undefined}
                    className={cn("w-20 px-2 py-2 text-end font-medium", {
                      "text-accent-primary": day === week.today,
                    })}
                  >
                    <span className="block">{heads[index].weekday}</span>
                    <span className="block text-caption-sm-regular">{heads[index].date}</span>
                  </th>
                ))}
                <th scope="col" className="w-24 px-3 py-2 text-end text-body-xs-medium">
                  {t("od-time:week.row_total")}
                </th>
              </tr>
            </thead>
            <tbody>
              {week.rows.map((row) => (
                <WeekRow
                  key={row.item?.id ?? "hidden"}
                  row={row}
                  days={week.days}
                  today={week.today}
                  workspaceSlug={workspaceSlug}
                />
              ))}
            </tbody>
            <tfoot>
              <tr className="border-t border-subtle bg-layer-1 text-body-xs-medium text-primary">
                <th scope="row" className="sticky start-0 bg-layer-1 px-3 py-2 text-start">
                  {t("od-time:week.day_total")}
                </th>
                {week.days.map((day, index) => (
                  <td key={day} className="px-2 py-2 text-end tabular-nums" dir="ltr">
                    <Cell
                      minutes={week.totals[index]}
                      label={week.totals[index] > 0 ? say(week.totals[index]) : t("od-time:week.none")}
                    />
                  </td>
                ))}
                <td className="px-3 py-2 text-end tabular-nums">{say(week.total)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      )}
      <p className="text-caption-sm-regular text-tertiary">{t("od-time:week.where")}</p>
    </div>
  );
});

type TRowProps = { row: TWeekRow; days: string[]; today: string; workspaceSlug: string };

function WeekRow({ row, days, today, workspaceSlug }: TRowProps) {
  const { t } = useTranslation();
  const { item } = row;
  const key = item && `${item.project_identifier}-${item.sequence_id}`;
  return (
    <tr className="border-b border-subtle last:border-b-0">
      <th scope="row" className="sticky start-0 max-w-72 bg-surface-1 px-3 py-2 text-start font-normal">
        {item ? (
          <Link
            href={`/${workspaceSlug}/browse/${key}/`}
            className="flex min-w-0 items-center gap-2 text-primary hover:text-accent-primary"
          >
            <bdi dir="ltr" className="shrink-0 text-tertiary">
              {key}
            </bdi>
            <bdi className="truncate">{item.name}</bdi>
            {row.running && (
              <span className="shrink-0 text-caption-sm-medium text-accent-primary">
                {t("od-time:panel.running_mark")}
              </span>
            )}
          </Link>
        ) : (
          <span className="text-tertiary">{t("od-time:week.hidden")}</span>
        )}
      </th>
      {days.map((day, index) => (
        <td
          key={day}
          className={cn("px-2 py-2 text-end text-primary tabular-nums", { "bg-layer-1": day === today })}
          dir="ltr"
        >
          <Cell
            minutes={row.minutes[index]}
            label={row.minutes[index] > 0 ? t(...durationKey(row.minutes[index])) : t("od-time:week.none")}
          />
        </td>
      ))}
      <td className="px-3 py-2 text-end text-body-xs-medium text-primary tabular-nums">
        {t(...durationKey(row.total))}
      </td>
    </tr>
  );
}

/** "1:05" for the eye, "1 h 5 min" for a screen reader. An empty day shows a faint dash. */
function Cell({ minutes, label }: { minutes: number; label: string }) {
  return (
    <>
      <span aria-hidden className={minutes > 0 ? undefined : "text-placeholder"}>
        {clockOf(minutes) || "–"}
      </span>
      <span className="sr-only">{label}</span>
    </>
  );
}
