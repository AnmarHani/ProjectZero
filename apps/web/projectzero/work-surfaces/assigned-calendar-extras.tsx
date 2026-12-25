// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useContext, useMemo, useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { TextButton } from "@makeplane/propel/components/text-button";
import { EIssuesStoreType } from "@plane/types";
import { useTranslation } from "@plane/i18n";
import { useCalendarView } from "@/hooks/store/use-calendar-view";
import { useIssues } from "@/hooks/store/use-issues";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import { calendarService } from "@/projectzero/calendar/calendar.service";
import { MeetingDialog } from "@/projectzero/calendar/meeting-dialog";
import { requestHref } from "@/projectzero/components/requests/detail/which-item";
import { clockText, rangeText } from "@/projectzero/meetings/times";
import { assignmentDays, assignmentRange, collectAssignments, type AssignmentDay } from "./assignment-days";

const Extras = createContext<{
  days: Map<string, AssignmentDay>;
  zone: string;
  slug: string;
  open: (id: string) => void;
} | null>(null);

export const AssignedCalendarExtras = observer(function AssignedCalendarExtras({ children }: { children: ReactNode }) {
  const { data: user } = useUser();
  const { currentWorkspace } = useWorkspace();
  const calendar = useCalendarView();
  const { issuesFilter } = useIssues(EIssuesStoreType.PROFILE);
  const layout = issuesFilter.issueFilters?.displayFilters?.calendar?.layout ?? "month";
  const dates = calendar.getStartAndEndDate(layout);
  if (!user || !currentWorkspace || !dates) return children;
  return (
    <Sources
      key={user.id}
      person={user.id}
      slug={currentWorkspace.slug}
      zone={user.user_timezone || "UTC"}
      first={dates.startDate}
      last={dates.endDate}
    >
      {children}
    </Sources>
  );
});

function Sources({
  person,
  slug,
  zone,
  first,
  last,
  children,
}: {
  person: string;
  slug: string;
  zone: string;
  first: string;
  last: string;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const [shared, setShared] = useState(false);
  const [open, setOpen] = useState<string>();
  const { data, error, mutate, isLoading } = useSWR(
    ["pz-assigned-calendar", person, slug, first, last, zone, shared],
    () => {
      const { start, end } = assignmentRange(first, last, zone);
      return collectAssignments((page) => calendarService.assigned(start, end, shared, page));
    },
    { refreshInterval: 60000, keepPreviousData: false }
  );
  const days = useMemo(
    () => (data && !error ? assignmentDays(data, first, last, zone) : new Map<string, AssignmentDay>()),
    [data, error, first, last, zone]
  );
  const extras = useMemo(() => ({ days, zone, slug, open: setOpen }), [days, zone, slug]);
  const selected = !error && open && data?.meetings.find((row) => row.id === open);
  return (
    <Extras.Provider value={extras}>
      <div className="flex h-full min-h-0 flex-col">
        <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-subtle px-4 py-1.5 text-body-xs-regular text-secondary">
          <span>{t("pz-calendar:assigned_sources")}</span>
          <div className="flex min-h-8 items-center gap-2 max-md:min-h-11">
            <Checkbox
              id="pz-shared-calendars"
              checked={shared}
              onCheckedChange={(value) => {
                setOpen(undefined);
                setShared(!!value);
              }}
            />
            <label htmlFor="pz-shared-calendars" className="cursor-pointer">
              {t("pz-calendar:show_shared")}
            </label>
          </div>
          {isLoading && <span role="status">{t("common.loading")}</span>}
          {error && (
            <div role="alert" className="flex items-center gap-1.5">
              {t("pz-calendar:assigned_error")}
              <TextButton variant="primary" size="md" label={t("common.retry")} onClick={() => void mutate()} />
            </div>
          )}
        </div>
        <div className="min-h-0 flex-1">{children}</div>
      </div>
      {selected && (
        <MeetingDialog
          date={first}
          workspaceSlug={slug}
          zone={zone}
          row={selected}
          onClose={() => setOpen(undefined)}
          onSaved={() => {
            setOpen(undefined);
            void mutate();
          }}
        />
      )}
    </Extras.Provider>
  );
}

export function AssignedCalendarDay({ date, marker = false }: { date: string; marker?: boolean }) {
  const context = useContext(Extras);
  const { t, currentLocale } = useTranslation();
  const today = context?.days.get(date);
  if (!today || !context) return null;
  if (marker)
    return (
      <span className="mt-1 size-1.5 rounded-full bg-accent-primary">
        <span className="sr-only">{t("pz-calendar:has_events")}</span>
      </span>
    );
  const { slug, zone, open } = context;
  const line =
    "flex min-h-9 w-full min-w-0 cursor-pointer flex-col items-start gap-0.5 rounded-md border border-subtle bg-layer-1 px-2 py-1 text-start text-body-xs-medium text-primary hover:bg-layer-1-hover max-md:min-h-11";
  return (
    <div className="flex min-w-0 flex-col gap-1 px-2 py-1" data-calendar-day={date}>
      {today.meetings.map((row) => (
        <button
          key={row.id}
          type="button"
          className={line}
          title={rangeText(row.starts_at, row.ends_at, currentLocale, zone)}
          onClick={() => open(row.id)}
        >
          <span className="max-w-full truncate text-caption-sm-medium text-accent-primary">
            {row.hosting || row.attending ? t("pz-calendar:title") : t("pz-calendar:tabs.shared")} ·{" "}
            {clockText(row.starts_at, currentLocale, zone)}
          </span>
          <bdi className="max-w-full truncate">{row.title}</bdi>
        </button>
      ))}
      {today.requests.map((row) => (
        <Link key={row.id} className={line} href={requestHref(slug, row.number)}>
          <span className="max-w-full truncate text-caption-sm-medium text-secondary">
            <bdi dir="ltr">{row.number}</bdi> ·{" "}
            {t(
              row.target_date
                ? "pz-calendar:request_due"
                : row.start_date
                  ? "pz-calendar:request_start"
                  : "pz-calendar:request_opened"
            )}
          </span>
          <bdi className="max-w-full truncate">{row.title}</bdi>
        </Link>
      ))}
    </div>
  );
}
