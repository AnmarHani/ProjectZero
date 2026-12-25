// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo, useState } from "react";
import { TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ListGroup } from "@/projectzero/components/list-group";
import { durationKey } from "@/projectzero/time/duration";
import { sharedCalendars, type Month } from "./agenda";
import type { CalendarData } from "./calendar.service";

type Props = {
  month: Month;
  data?: CalendarData;
  selected?: string;
  onSelect: (owner: string | null) => void;
};

const columns =
  "grid grid-cols-[minmax(0,1fr)_5.25rem_4.5rem] items-center gap-x-2 px-3 sm:grid-cols-[minmax(0,1fr)_9rem_8rem] sm:gap-x-4";

export function SharedCalendars({ month, data, selected, onSelect }: Props) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState(true);
  const owners = useMemo(() => (data ? sharedCalendars(month, data) : []), [month, data]);
  if (!owners.length) return null;
  const title = t("pz-calendar:compare");

  return (
    <div className="mb-5 overflow-hidden rounded-lg border border-subtle">
      <ListGroup
        name={title}
        isExpanded={expanded}
        onToggle={() => setExpanded(!expanded)}
        heading={
          <>
            <span className="flex min-h-8 items-center text-body-sm-medium text-primary sm:min-h-6">{title}</span>
            <span className="rounded-sm bg-layer-2 px-1.5 text-body-xs-medium text-secondary">{owners.length}</span>
          </>
        }
      >
        <p className="px-3 py-2 text-body-xs-regular text-secondary">
          {t("pz-calendar:comparison_hint", { month: month.label })}
        </p>
        <div className="vertical-scrollbar max-h-56 scroll-pt-11 overflow-y-auto">
          <div aria-hidden className={cn(columns, "sticky top-0 bg-surface-1 pb-2 text-body-xs-medium text-secondary")}>
            <span>{t("pz-calendar:owner")}</span>
            <span className="text-end">{t("pz-calendar:booked")}</span>
            <span className="text-end">{t("pz-calendar:tasks")}</span>
          </div>
          {owners.map(({ id, name, minutes, openTasks }) => {
            const active = selected === id;
            const duration = t(...durationKey(minutes));
            return (
              <button
                key={id}
                type="button"
                aria-pressed={active}
                onClick={() => onSelect(active ? null : id)}
                className={cn(
                  columns,
                  "min-h-11 w-full cursor-pointer border-t border-subtle py-2 text-start text-body-sm-regular text-primary tabular-nums outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset sm:min-h-9",
                  active && "bg-accent-subtle text-accent-primary"
                )}
              >
                <span className="flex min-w-0 items-center gap-1.5 text-body-sm-medium">
                  <bdi className="min-w-0 wrap-anywhere">{name}</bdi>
                  {active && <TickOutline className="size-4 shrink-0" aria-hidden />}
                </span>
                <span className="text-end">
                  <span aria-hidden>{duration}</span>
                  <span className="sr-only">{t("pz-calendar:scheduled", { duration })}</span>
                </span>
                {openTasks !== undefined && (
                  <span className="text-end">
                    <span aria-hidden>{openTasks}</span>
                    <span className="sr-only">{t("pz-calendar:open_tasks", { count: openTasks })}</span>
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </ListGroup>
    </div>
  );
}
