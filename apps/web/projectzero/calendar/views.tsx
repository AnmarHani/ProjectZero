// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Button } from "@makeplane/propel/components/button";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { clockText, rangeText } from "@/projectzero/meetings/times";
import { durationKey } from "@/projectzero/time/duration";
import type { Day, Month } from "./agenda";

type Props = {
  month: Month;
  days: Day[];
  today: string;
  date: string;
  zone: string;
  grid: boolean;
  open: (id: string) => void;
  onDay: (date: string) => void;
  empty: "empty" | "no_shares" | "no_results";
  clear: () => void;
  create: () => void;
};

export function CalendarViews({ days, month, today, date, zone, grid, open, onDay, empty, clear, create }: Props) {
  const { t, currentLocale } = useTranslation();
  const booked = days.filter((day) => day.meetings.length);
  const chosen = days.find((day) => day.key === date);
  const agenda = grid && chosen ? [chosen] : booked;
  return (
    <div className={cn(grid && "grid items-start gap-x-5 xl:grid-cols-[minmax(0,1fr)_20rem]")}>
      {grid && (
        <div className="mb-5 grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-subtle bg-layer-2 text-center">
          {month.weekdays.map((name) => (
            <span key={name} className="truncate py-2 text-body-xs-medium text-secondary">
              {name}
            </span>
          ))}
          {days.map(({ key, name, minutes, meetings }, index) => (
            <button
              key={key}
              style={index === 0 ? { gridColumnStart: month.offset + 1 } : undefined}
              type="button"
              aria-label={t("pz-calendar:day", {
                date: name,
                count: meetings.length,
                duration: t(...durationKey(minutes)),
              })}
              aria-pressed={date === key}
              onClick={() => onDay(key)}
              className={cn(
                "flex min-h-12 min-w-0 cursor-pointer flex-col items-center gap-1 bg-surface-1 p-1 text-body-xs-medium text-primary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset md:min-h-24 md:items-stretch md:p-2",
                date === key && "bg-accent-subtle ring-1 ring-accent-strong ring-inset"
              )}
            >
              <span className="flex items-center justify-between gap-1">
                <span
                  className={cn(
                    "grid size-6 shrink-0 place-content-center rounded-full",
                    today === key && "bg-accent-primary text-on-color"
                  )}
                >
                  {index + 1}
                </span>
                {minutes > 0 && (
                  <span className="hidden truncate text-caption-md-regular text-secondary md:block">
                    {t(...durationKey(minutes))}
                  </span>
                )}
              </span>
              {meetings.length > 0 && (
                <span className="rounded-md bg-accent-subtle px-1.5 text-caption-md-regular text-accent-primary md:hidden">
                  {meetings.length}
                </span>
              )}
              {meetings.slice(0, 2).map((row) => (
                <span
                  key={row.id}
                  className={cn(
                    "hidden truncate rounded-sm border-s-2 border-accent-strong bg-accent-subtle px-1 text-start text-caption-md-regular text-primary md:block",
                    row.cancelled && "line-through"
                  )}
                >
                  <bdi>
                    {Date.parse(row.starts_at) < Date.parse(days[index].start)
                      ? "…"
                      : clockText(row.starts_at, currentLocale, zone)}
                  </bdi>{" "}
                  <bdi>{row.title}</bdi>
                </span>
              ))}
              {meetings.length > 2 && (
                <span className="hidden text-start text-caption-md-regular text-secondary md:block">
                  +{meetings.length - 2}
                </span>
              )}
            </button>
          ))}
        </div>
      )}
      {!booked.length ? (
        <EmptyStateDetailed
          align="center"
          title={t(`pz-calendar:${empty}`)}
          description={t(`pz-calendar:${empty}_hint`)}
          customButton={
            empty === "no_shares" ? undefined : (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t(empty === "empty" ? "pz-calendar:new" : "pz-calendar:clear")}
                onClick={empty === "empty" ? create : clear}
              />
            )
          }
        />
      ) : (
        agenda.map((day) => (
          <section key={day.key} className="mb-5 min-w-0">
            <h3
              className="flex flex-wrap items-center gap-2 rounded-md bg-layer-2 px-3 py-2 text-body-sm-medium text-primary"
              aria-live={grid ? "polite" : undefined}
            >
              {day.key === today && <span className="text-accent-primary">{t("pz-calendar:today")}</span>}
              {day.name}
              <span className="ms-auto text-body-xs-regular text-secondary">
                {t("pz-calendar:scheduled", { duration: t(...durationKey(day.minutes)) })}
              </span>
            </h3>
            {!day.meetings.length && (
              <div className="flex flex-wrap items-center gap-3 p-3 text-body-sm-regular text-secondary">
                {t("pz-calendar:free")}
                <Button variant="secondary" size="md" stretch="auto" label={t("pz-calendar:new")} onClick={create} />
              </div>
            )}
            {day.meetings.map((row) => {
              const role = row.hosting
                ? "hosting"
                : row.attending
                  ? "attending"
                  : row.shared_by.length
                    ? "shared"
                    : null;
              const sameDay = Date.parse(row.starts_at) >= Date.parse(day.start) && Date.parse(row.ends_at) < day.end;
              return (
                <button
                  type="button"
                  key={row.id}
                  onClick={() => open(row.id)}
                  className="flex w-full cursor-pointer flex-wrap items-center gap-x-4 gap-y-1 border-b border-subtle px-3 py-3 text-start text-body-xs-regular text-secondary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
                >
                  <span className={cn("w-full tabular-nums", !grid && "sm:w-44")}>
                    {sameDay ? (
                      <>
                        {clockText(row.starts_at, currentLocale, zone)} – {clockText(row.ends_at, currentLocale, zone)}
                      </>
                    ) : (
                      rangeText(row.starts_at, row.ends_at, currentLocale, zone)
                    )}
                  </span>
                  <span className="flex min-w-0 flex-1 flex-col gap-1">
                    <bdi className={cn("truncate text-body-sm-medium text-primary", row.cancelled && "line-through")}>
                      {row.title}
                    </bdi>
                    <span className="truncate">
                      {[row.host?.name, ...row.attendees.map((p) => p.name), row.place].filter(Boolean).join(" · ")}
                    </span>
                  </span>
                  <span className="flex flex-col items-end gap-1">
                    {row.cancelled ? (
                      <span className="text-danger-primary">{t("pz-calendar:cancelled")}</span>
                    ) : (
                      role && <span>{t(`pz-calendar:tabs.${role}`)}</span>
                    )}
                    {row.source === "calendly" && (
                      <span className="text-caption-md-regular text-tertiary">Calendly</span>
                    )}
                  </span>
                </button>
              );
            })}
          </section>
        ))
      )}
    </div>
  );
}
