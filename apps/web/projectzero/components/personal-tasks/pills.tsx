// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { DueDateOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { getDate, getIssueDueDateClassName, renderFormattedPayloadDate } from "@plane/utils";
import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { useUserProfile } from "@/hooks/store/user";
import type { TPersonalTask, TPersonalTaskChange } from "@/projectzero/services/personal-task.service";

type Props = {
  task: Pick<TPersonalTask, "due_on" | "priority"> & { done_at?: string | null };
  onChange: (values: Pick<TPersonalTaskChange, "due_on" | "priority">) => void;
};

/** Due date and priority, as Plane shows them on a work item. */
export const PersonalTaskPills = observer(function PersonalTaskPills({ task, onChange }: Props) {
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  return (
    <>
      <DateSelect
        value={getDate(task.due_on) ?? null}
        onChange={(date) => onChange({ due_on: renderFormattedPayloadDate(date) ?? null })}
        placeholder={t("common.order_by.due_date")}
        tooltipHeading={t("common.order_by.due_date")}
        icon={<DueDateOutline />}
        weekStartsOn={profile?.start_of_the_week}
        variant="pill-md"
        className={task.done_at ? "" : getIssueDueDateClassName(task.due_on, "unstarted")}
        clearable
        showTooltip
      />
      <PrioritySelect value={task.priority} onChange={(priority) => onChange({ priority })} variant="pill-md" tooltip />
    </>
  );
});
