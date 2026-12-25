// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Link, useParams } from "react-router";
import { observer } from "mobx-react";
import useSWR, { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Switch } from "@makeplane/propel/components/switch";
import { MoreHorizontalOutline, RepeatOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { useAccess } from "@/projectzero/store/use-access";
import { dayText } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { matchesSchedule } from "../schedule-search";
import { templateService } from "@/projectzero/services/template.service";
import type { TSchedule } from "@/projectzero/services/template.service";
import { RepeatDialog } from "./repeat-dialog";
import { isSchedulesKey, schedulesKey, useScheduleText } from "./schedule-text";

function LastResult({ schedule }: { schedule: TSchedule }) {
  const { workspaceSlug } = useParams();
  const { t, currentLocale } = useTranslation();
  const last = schedule.last_run;
  if (!last) return null;
  const state =
    last.state === "done" ? "made" : last.state === "queued" || last.state === "running" ? "pending" : last.state;
  const text = t("pz-templates:repeat.last_" + state, { date: dayText(last.at, currentLocale) });
  return last.id ? (
    <Link className="w-fit text-link-primary hover:underline" to={`/${workspaceSlug}/templates/runs/${last.id}`}>
      {text}
    </Link>
  ) : (
    <span>{text}</span>
  );
}

/** The API orders active schedules before ended schedules. Search the whole active list. */
async function listed(project?: string) {
  const results: TSchedule[] = [];
  let cursor: string | null = null;
  do {
    // eslint-disable-next-line no-await-in-loop -- Only the previous page can provide the next cursor.
    const page = await templateService.schedules({ project, cursor });
    results.push(...page.results.filter((item) => item.state !== "ended"));
    cursor = page.results.some((item) => item.state === "ended") ? null : page.next_cursor;
  } while (cursor);
  return results;
}

/** The library reuses one viewer-specific list, without exposing another person's schedules. */
export function useOwnScheduleHint(viewer: string, enabled: boolean) {
  const { currentLocale } = useTranslation();
  const describe = useScheduleText();
  const { data, error } = useSWR(enabled ? schedulesKey({}, viewer, currentLocale) : null, () => listed());
  return (templateId: string) => {
    const next = !error && data?.find((item) => item.mine && item.template.id === templateId);
    return next ? describe(next) : null;
  };
}

type ListProps = {
  /** One project's, or without it the person's own. */
  projectId?: string;
  emptyText: string;
  query?: string;
};

/**
 * Schedules with when the next one starts, how the last one went, and a switch that pauses each. A paused one says why.
 */
export const ScheduleList = observer(function ScheduleList({ projectId, emptyText, query = "" }: ListProps) {
  const { t, currentLocale } = useTranslation();
  const { me } = useAccess();
  const scheduleText = useScheduleText();
  const { mutate } = useSWRConfig();
  const [opened, setOpened] = useState<{ schedule: TSchedule; takeOver?: boolean; stop?: boolean } | null>(null);
  const [switching, setSwitching] = useState<string | null>(null);
  const {
    data,
    error,
    isLoading,
    mutate: reload,
  } = useSWR(me ? schedulesKey({ project: projectId }, me.id, currentLocale) : null, () => listed(projectId), {
    refreshInterval: (schedules) =>
      schedules?.some((item) => item.last_run?.state === "running" || item.last_run?.state === "queued") ? 3000 : 0,
  });

  const turn = async (schedule: TSchedule, on: boolean | "run") => {
    setSwitching(schedule.id);
    try {
      if (on === "run") {
        await templateService.runNow(schedule.id);
        setToast({ type: "success", title: t("pz-templates:repeat.made") });
      } else await templateService.changeSchedule(schedule.id, { state: on ? "on" : "paused" });
      await mutate(isSchedulesKey);
    } catch (refusal) {
      void reload();
      setToast({
        type: "error",
        title: t("pz-templates:repeat.not_changed"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
    } finally {
      setSwitching(null);
    }
  };

  const list = () => {
    if (error) return <CouldNotLoad title={t("pz-templates:repeat.could_not_load")} retry={reload} />;
    if (isLoading || !data)
      return (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="72px" />
          <Loader.Item height="72px" />
        </Loader>
      );
    const shown = data.filter((one) => matchesSchedule(one.template.label, query));
    if (shown.length === 0) return <p className="text-body-sm-regular text-tertiary">{emptyText}</p>;
    return (
      <ul className="flex flex-col gap-3">
        {shown.map((schedule) => {
          const name = schedule.template.label ?? t("pz-templates:repeat.a_template");
          return (
            <li key={schedule.id} data-schedule={schedule.id}>
              <SettingsBoxedControlItem
                icon={<RepeatOutline className="size-5 text-secondary" aria-hidden="true" />}
                title={<bdi className="wrap-anywhere">{name}</bdi>}
                description={
                  <span className="flex flex-col gap-0.5">
                    <span>{scheduleText(schedule)}</span>
                    {schedule.pause_message && <span>{schedule.pause_message}</span>}
                    <span className="text-tertiary">
                      {!projectId && (
                        <>
                          <bdi>{schedule.project.name}</bdi> ·{" "}
                        </>
                      )}
                      {t("pz-templates:repeat.by", { person: schedule.owner.display_name })}
                    </span>
                    <LastResult schedule={schedule} />
                  </span>
                }
                control={
                  <div className="flex items-center gap-3">
                    {schedule.can.resume_as_me && (
                      <Button
                        variant="secondary"
                        size="sm"
                        stretch="auto"
                        label={t("pz-templates:repeat.take_over")}
                        disabled={!!switching}
                        onClick={() => setOpened({ schedule, takeOver: true })}
                      />
                    )}
                    <Switch
                      size="md"
                      checked={schedule.state === "on"}
                      onCheckedChange={(on) => void turn(schedule, on)}
                      disabled={!!switching || !(schedule.can.pause || schedule.can.resume)}
                      aria-label={t("pz-templates:repeat.switch", { name })}
                    />
                    <Menu>
                      <MenuTrigger
                        render={
                          <IconButton
                            variant="ghost"
                            size="sm"
                            disabled={!!switching}
                            aria-label={t("pz-templates:more", { name })}
                            icon={<Icon icon={MoreHorizontalOutline} />}
                          />
                        }
                      />
                      <MenuContent side="bottom" align="end">
                        <MenuItem
                          label={t(schedule.can.change ? "pz-templates:repeat.change" : "pz-templates:repeat.open")}
                          onClick={() => setOpened({ schedule })}
                        />
                        {schedule.can.run_now && (
                          <MenuItem
                            label={t("pz-templates:repeat.run_now")}
                            onClick={() => void turn(schedule, "run")}
                          />
                        )}
                        {schedule.can.delete && (
                          <MenuItem
                            label={t("pz-templates:repeat.stop")}
                            onClick={() => setOpened({ schedule, stop: true })}
                          />
                        )}
                      </MenuContent>
                    </Menu>
                  </div>
                }
              />
            </li>
          );
        })}
      </ul>
    );
  };

  return (
    <>
      {list()}
      {opened && <RepeatDialog {...opened} onClose={() => setOpened(null)} />}
    </>
  );
});

/** Repeating work has one page. Everywhere else that it belongs to, this line leads there. */
export function RepeatingWorkLink({ projectId }: { projectId?: string }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  return (
    <Link
      className="flex w-fit items-center gap-1.5 rounded-sm text-body-xs-medium text-accent-primary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
      to={`/${workspaceSlug}/automations/repeating/${projectId ? `?project=${projectId}` : ""}`}
    >
      <RepeatOutline className="size-4 shrink-0" aria-hidden="true" />
      {t(projectId ? "pz-templates:repeat.open_in_project" : "pz-templates:repeat.section_title")}
    </Link>
  );
}
