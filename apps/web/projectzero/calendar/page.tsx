// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { CalendarOutline, ChevronLeftOutline, ChevronRightOutline, SearchOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
import { useUser, useUserProfile } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { wallClock } from "@/projectzero/fields/time";
import { durationKey } from "@/projectzero/time/duration";
import { useDay } from "@/projectzero/your-work/use-day";
import { filterMeetings, monthRange, peopleFor, roles, schedule, type Role } from "./agenda";
import { calendarService, type Person, type MeetingRow } from "./calendar.service";
import { SharedCalendars } from "./shared-calendars";
import { CalendarViews } from "./views";
import { MeetingDialog } from "./meeting-dialog";
import { ShareDialog } from "./share-dialog";
import { Calendly } from "./calendly";

type Props = { workspaceSlug: string; userId: string; zone: string; firstDay: number; today: string };

export const MeetingsPage = observer(function MeetingsPage({ workspaceSlug }: { workspaceSlug: string }) {
  const { data: user } = useUser();
  const { data: profile } = useUserProfile();
  const today = useDay();
  if (!user) return <ViewListLoader />;
  return (
    <CalendarPage
      key={user.id}
      workspaceSlug={workspaceSlug}
      userId={user.id}
      zone={user.user_timezone || "UTC"}
      firstDay={profile?.start_of_the_week ?? 0}
      today={today}
    />
  );
});

function CalendarPage({ workspaceSlug, userId, zone, firstDay, today }: Props) {
  const { t, currentLocale } = useTranslation();
  const [date, setDate] = useState(today);
  const [tab, setTab] = useState<Role>("all");
  const [query, setQuery] = useState("");
  const [person, setPerson] = useState<string | null>(null);
  const [grid, setGrid] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const monthKey = date.slice(0, 7);
  const month = useMemo(
    () => monthRange(monthKey, currentLocale, zone, firstDay),
    [monthKey, currentLocale, zone, firstDay]
  );
  const { data, error, mutate } = useSWR(
    ["pz-calendar", userId, month.start, month.end],
    () => calendarService.list(month.start, month.end),
    { refreshInterval: 60000 }
  );
  const available = error ? undefined : data;
  const all = { id: "all", name: t(tab === "shared" ? "pz-calendar:all_calendars" : "pz-calendar:everyone") };
  const options = available ? peopleFor(available, tab) : [];
  const selected = options.find((p) => p.id === person);
  const openTasks = selected?.id ? available?.open_tasks?.[selected.id] : undefined;
  const rows = available ? filterMeetings(available, tab, query, selected?.id ?? null) : [];
  const days = schedule(month, rows);
  const minutes = days.reduce((sum, day) => sum + day.minutes, 0);
  const current = available?.results.find((row) => row.id === open);
  const clear = () => {
    setQuery("");
    setTab("all");
    setPerson(null);
  };
  const saved = (row?: MeetingRow) => {
    setOpen(null);
    if (row) {
      clear();
      setDate(wallClock(new Date(row.starts_at), zone)[0]);
    }
    void mutate();
  };
  const title = t("pz-calendar:title");
  const search = t("pz-calendar:search");
  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem className="min-w-0">
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink label={title} icon={<CalendarOutline className="size-4 text-tertiary" />} isLast />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem>
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-calendar:new")}
                onClick={() => setOpen("new")}
              />
            </Header.RightItem>
          </Header>
        }
      />
      <div className="vertical-scrollbar scrollbar-lg size-full overflow-y-auto">
        <div className="flex flex-wrap items-center justify-between gap-x-4 border-b border-subtle px-page-x">
          <div className="min-w-0 overflow-x-auto">
            <Tabs variant="underline" value={tab} onValueChange={(v) => setTab(v as Role)}>
              <TabsList aria-label={title}>
                {roles.map((role) => (
                  <Tab key={role} value={role} label={t(`pz-calendar:tabs.${role}`)} />
                ))}
              </TabsList>
            </Tabs>
          </div>
          <div className="flex flex-wrap items-center gap-2 py-2">
            <Calendly userId={userId} zone={zone} refresh={mutate} />
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-calendar:share")}
              disabled={!available}
              onClick={() => setSharing(true)}
            />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 border-b border-subtle px-page-x py-3">
          <label className="flex h-9 w-full min-w-0 items-center gap-2 rounded-md border border-subtle px-2 focus-within:border-accent-strong sm:max-w-72">
            <SearchOutline className="size-4 shrink-0 text-tertiary" />
            <input
              type="search"
              className="min-w-0 flex-1 bg-transparent text-body-sm-regular text-primary outline-none"
              placeholder={search}
              aria-label={search}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div className="min-w-0 flex-1 sm:max-w-56">
            <Select<Person>
              value={selected ?? all}
              getValues={() => [all, ...options]}
              getOptionLabel={(p) => p.name}
              getOptionValue={(p) => p.id}
              onChange={(id) => setPerson(id === "all" ? null : id)}
              placeholder={all.name}
              emptyMessage={t("pz-calendar:no_people")}
              pinSelected={false}
            >
              <Select.Trigger variant="select-md" className="w-full min-w-0">
                <Select.Value />
              </Select.Trigger>
            </Select>
          </div>
          <div className="ms-auto flex gap-1">
            {[false, true].map((value) => (
              <Button
                key={String(value)}
                variant={grid === value ? "primary" : "secondary"}
                size="md"
                stretch="auto"
                aria-pressed={grid === value}
                label={t(value ? "pz-calendar:calendar" : "pz-calendar:agenda")}
                onClick={() => setGrid(value)}
              />
            ))}
          </div>
        </div>
        <div className="px-page-x pb-10">
          <div className="flex flex-wrap items-center gap-2 py-4">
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
              label={t(grid ? "pz-calendar:today" : "pz-calendar:month")}
              onClick={() => setDate(today)}
            />
            <span
              className="ms-auto flex flex-wrap items-center gap-x-3 gap-y-1 text-body-xs-regular text-tertiary"
              aria-live="polite"
            >
              {openTasks !== undefined && (
                <span className="text-body-xs-medium text-primary">
                  {t("pz-calendar:open_tasks", { count: openTasks })}
                </span>
              )}
              {available && (
                <span className="text-body-xs-medium text-primary">
                  {t(tab === "shared" && query.trim() ? "pz-calendar:matching_scheduled" : "pz-calendar:scheduled", {
                    duration: t(...durationKey(minutes)),
                  })}
                </span>
              )}
              <bdi>{zone}</bdi>
            </span>
          </div>
          {tab === "shared" && (
            <SharedCalendars data={available} month={month} selected={selected?.id} onSelect={setPerson} />
          )}
          {error ? (
            <CouldNotLoad title={t("pz-calendar:load_error")} retry={mutate} />
          ) : !available ? (
            <ViewListLoader />
          ) : (
            <CalendarViews
              days={days}
              month={month}
              today={today}
              date={date}
              zone={zone}
              grid={grid}
              onDay={setDate}
              open={setOpen}
              empty={
                tab === "shared" && !available.shared_by.length
                  ? "no_shares"
                  : query || selected || tab !== "all"
                    ? "no_results"
                    : "empty"
              }
              clear={clear}
              create={() => setOpen("new")}
            />
          )}
        </div>
      </div>
      {(open === "new" || current) && (
        <MeetingDialog
          key={open}
          row={current}
          workspaceSlug={workspaceSlug}
          date={date}
          zone={zone}
          onClose={() => setOpen(null)}
          onSaved={saved}
        />
      )}
      {sharing && available && (
        <ShareDialog
          viewers={available.shared_with}
          owners={available.shared_by}
          onClose={() => setSharing(false)}
          refresh={mutate}
        />
      )}
    </>
  );
}
