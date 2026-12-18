// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR, { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Switch } from "@makeplane/propel/components/switch";
import { RepeatOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { dayText } from "@/orgdesk/i18n/dates";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TSchedule } from "@/orgdesk/services/template.service";
import { RepeatDialog } from "./repeat-dialog";
import { isSchedulesKey, schedulesKey, useScheduleText } from "./schedule-text";

/** Who made it, or in a list of one's own where it makes work, and how its last occurrence went. */
function useAboutLine(showProject: boolean) {
  const { t, currentLocale } = useTranslation();
  return (schedule: TSchedule) => {
    const by = showProject
      ? t("od-templates:repeat.in_project", { project: schedule.project.name })
      : t("od-templates:repeat.by", { person: schedule.owner.display_name });
    const last = schedule.last_run;
    if (!last) return by;
    const failed = last.state === "failed" || last.state === "partly";
    const date = dayText(last.at, currentLocale);
    return `${by} · ${t(failed ? "od-templates:repeat.last_failed" : "od-templates:repeat.last_made", { date })}`;
  };
}

type ListProps = {
  /** One project's, or without it the person's own. */
  projectId?: string;
  emptyText: string;
};

/**
 * Schedules with when the next one starts, how the last one went, and a switch that pauses each. A paused one says why.
 */
export const ScheduleList = observer(function ScheduleList({ projectId, emptyText }: ListProps) {
  const { t } = useTranslation();
  const scheduleText = useScheduleText();
  const aboutLine = useAboutLine(!projectId);
  const { mutate } = useSWRConfig();
  const [opened, setOpened] = useState<TSchedule | null>(null);
  const [switching, setSwitching] = useState<string | null>(null);
  const {
    data,
    error,
    isLoading,
    mutate: reload,
  } = useSWR(schedulesKey({ project: projectId }), () => templateService.schedules({ project: projectId }));

  const turn = async (schedule: TSchedule, on: boolean) => {
    setSwitching(schedule.id);
    try {
      await templateService.changeSchedule(schedule.id, { state: on ? "on" : "paused" });
      await mutate(isSchedulesKey);
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("od-templates:repeat.not_changed"),
        message: (refusal as TOdError).message || t("od-common:try_again"),
      });
    } finally {
      setSwitching(null);
    }
  };

  const list = () => {
    if (error) return <CouldNotLoad title={t("od-templates:repeat.could_not_load")} retry={reload} />;
    if (isLoading || !data)
      return (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="72px" />
          <Loader.Item height="72px" />
        </Loader>
      );
    const shown = data.results.filter((one) => one.state !== "ended");
    if (shown.length === 0) return <p className="text-body-sm-regular text-tertiary">{emptyText}</p>;
    return (
      <ul className="flex flex-col gap-3">
        {shown.map((schedule) => {
          const name = schedule.template.label ?? t("od-templates:repeat.a_template");
          return (
            <li key={schedule.id}>
              <SettingsBoxedControlItem
                icon={<RepeatOutline className="size-5 text-secondary" aria-hidden="true" />}
                title={name}
                description={
                  <span className="flex flex-col gap-0.5">
                    <span>{scheduleText(schedule)}</span>
                    {schedule.pause_message && <span>{schedule.pause_message}</span>}
                    <span className="text-tertiary">{aboutLine(schedule)}</span>
                  </span>
                }
                control={
                  <div className="flex items-center gap-3">
                    <Button
                      variant="secondary"
                      size="md"
                      stretch="auto"
                      label={t("od-templates:repeat.open")}
                      onClick={() => setOpened(schedule)}
                    />
                    <Switch
                      size="md"
                      checked={schedule.state === "on"}
                      onCheckedChange={(on) => void turn(schedule, on)}
                      disabled={switching === schedule.id || !(schedule.can.pause || schedule.can.resume)}
                      aria-label={t("od-templates:repeat.switch", { name })}
                    />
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
      {opened && <RepeatDialog schedule={opened} onClose={() => setOpened(null)} />}
    </>
  );
});

/** The section "Repeating work" of a project's Automations page (FR-24.64): every schedule that makes work there. */
export function OrgdeskRepeatingWork({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  return (
    <section className="mt-10 flex w-full flex-col gap-4">
      <SettingsHeading
        title={t("od-templates:repeat.section_title")}
        description={t("od-templates:repeat.section_about")}
      />
      <ScheduleList projectId={projectId} emptyText={t("od-templates:repeat.none_in_project")} />
    </section>
  );
}
