// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { RepeatOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { useAccess } from "@/projectzero/store/use-access";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { templateService } from "@/projectzero/services/template.service";
import { RepeatDialog } from "./repeat-dialog";
import { schedulesKey, useScheduleText } from "./schedule-text";

type Props = { projectId: string; issueId: string; disabled: boolean };

/**
 * The row "Repeats" of a work item's Properties panel: "Does not repeat", or how often and the next day of
 * the schedule that repeats it, or that made it. Whoever may add work items sets one up; only its owner and the
 * project's managers open one that exists.
 */
export const ProjectZeroRepeatsRow = observer(function ProjectZeroRepeatsRow({ projectId, issueId, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const { me, can } = useAccess();
  const scheduleText = useScheduleText();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const issue = getIssueById(issueId);
  const [open, setOpen] = useState(false);
  const { data, error } = useSWR(me ? schedulesKey({ work_item: issueId }, me.id, currentLocale) : null, () =>
    templateService.schedules({ work_item: issueId })
  );
  if (error || !issue) return null;
  const schedule = data?.results.find((one) => one.state !== "ended") ?? null;
  const mayOpen = schedule
    ? schedule.can.change || schedule.can.delete
    : !disabled && !!data && can("project.items.write", { project: projectId });
  const text = schedule ? scheduleText(schedule) : t("pz-templates:repeat.never");

  return (
    <SidebarPropertyListItem icon={RepeatOutline} label={t("pz-templates:repeat.title")}>
      <button
        type="button"
        aria-label={t("pz-templates:repeat.title") + " · " + text}
        disabled={!mayOpen}
        onClick={() => setOpen(true)}
        className={cn(
          "flex min-h-8 w-full grow items-center rounded-md px-2 py-1 text-start text-body-xs-regular",
          schedule ? "text-primary" : "text-placeholder",
          mayOpen ? "hover:bg-layer-transparent-hover" : "cursor-default"
        )}
      >
        {data ? text : ""}
      </button>
      {open &&
        (schedule ? (
          <RepeatDialog schedule={schedule} onClose={() => setOpen(false)} />
        ) : (
          <RepeatDialog
            workItem={{ id: issueId, projectId, start: issue.start_date ?? null, due: issue.target_date ?? null }}
            onClose={() => setOpen(false)}
          />
        ))}
    </SidebarPropertyListItem>
  );
});
