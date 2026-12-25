// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { ReactNode } from "react";
import { groupBy } from "lodash-es";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser, useUserProfile } from "@/hooks/store/user";
import { monthRange } from "@/projectzero/calendar/agenda";
import { wallClock } from "@/projectzero/fields/time";
import { useDay } from "@/projectzero/your-work/use-day";
import type { TRow } from "./groups";

type Props = { rows: TRow[]; children: (rows: TRow[]) => ReactNode };

/** A month of requests, each on the day its time target ends, or else on the day it was sent. Below it, the chosen day
 * as a list. */
export const RequestCalendar = observer(function RequestCalendar({ rows, children }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { data: profile } = useUserProfile();
  const today = useDay();
  const [date, setDate] = useState(today);
  const zone = user?.user_timezone || "UTC";
  const month = monthRange(date.slice(0, 7), currentLocale, zone, profile?.start_of_the_week ?? 0);
  const byDay = groupBy(rows, (row) => wallClock(new Date(row.due_at ?? row.submitted_at), zone)[0]);
  const chosen = month.days.find((day) => day.key === date);

  return (
    <div>
      <div className="flex flex-col gap-3 px-page-x py-3">
        <div className="flex flex-wrap items-center gap-2">
          <IconButton
            variant="secondary"
            size="md"
            aria-label={t("pz-calendar:previous")}
            icon={<ChevronLeftOutline className="size-4 rtl:-scale-x-100" />}
            onClick={() => setDate(month.previous + "-01")}
          />
          <IconButton
            variant="secondary"
            size="md"
            aria-label={t("pz-calendar:next")}
            icon={<ChevronRightOutline className="size-4 rtl:-scale-x-100" />}
            onClick={() => setDate(month.next + "-01")}
          />
          <h2 className="text-h5-medium text-primary" aria-live="polite">
            {month.label}
          </h2>
          <Button
            variant="ghost"
            size="md"
            stretch="auto"
            label={t("pz-calendar:today")}
            onClick={() => setDate(today)}
          />
          <span className="text-body-xs-regular text-tertiary md:ms-auto">
            {t("pz-department-requests:calendar_about")}
          </span>
        </div>
        <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-subtle bg-layer-2 text-center">
          {month.weekdays.map((name) => (
            <span key={name} className="truncate py-2 text-body-xs-medium text-secondary">
              {name}
            </span>
          ))}
          {month.days.map(({ key, name }, index) => {
            const held = byDay[key] ?? [];
            return (
              <button
                key={key}
                type="button"
                style={index === 0 ? { gridColumnStart: month.offset + 1 } : undefined}
                aria-label={t("pz-department-requests:day", { date: name, count: held.length })}
                aria-pressed={date === key}
                onClick={() => setDate(key)}
                className={cn(
                  "flex min-h-12 min-w-0 cursor-pointer flex-col items-center gap-1 bg-surface-1 p-1 text-body-xs-medium text-primary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset md:min-h-24 md:items-stretch md:p-2",
                  date === key && "bg-accent-subtle ring-1 ring-accent-strong ring-inset"
                )}
              >
                <span
                  className={cn(
                    "grid size-6 shrink-0 place-content-center rounded-full",
                    today === key && "bg-accent-primary text-on-color"
                  )}
                >
                  {index + 1}
                </span>
                {held.length > 0 && (
                  <span className="rounded-md bg-accent-subtle px-1.5 text-caption-md-regular text-accent-primary md:hidden">
                    {held.length}
                  </span>
                )}
                {held.slice(0, 3).map((row) => (
                  <span
                    key={row.id}
                    className={cn(
                      "hidden truncate rounded-sm border-s-2 bg-accent-subtle px-1 text-start text-caption-md-regular text-primary md:block",
                      row.target?.state === "late" ? "border-danger-strong" : "border-accent-strong"
                    )}
                  >
                    <bdi dir="ltr">{row.ref}</bdi> <bdi>{row.name}</bdi>
                  </span>
                ))}
                {held.length > 3 && (
                  <span className="hidden text-start text-caption-md-regular text-secondary md:block">
                    +{held.length - 3}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
      {chosen && (
        <section aria-label={chosen.name}>
          <Row className="py-2 text-body-sm-medium text-primary">
            {t("pz-department-requests:day", { date: chosen.name, count: byDay[date]?.length ?? 0 })}
          </Row>
          {byDay[date] ? (
            children(byDay[date])
          ) : (
            <Row className="py-3 text-body-sm-regular text-tertiary">{t("pz-department-requests:free_day")}</Row>
          )}
        </section>
      )}
    </div>
  );
});
