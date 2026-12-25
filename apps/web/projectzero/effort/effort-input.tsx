// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { observer } from "mobx-react";
import { HourglassOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import type { TCompact } from "@/projectzero/fields/inputs/frame";
import { TypedInput } from "@/projectzero/fields/inputs/typed";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { refreshTime } from "@/projectzero/time/refresh";
import { effortService } from "./effort.service";
import { parseEffort } from "./text";
import { useEffort, useEffortText } from "./use-effort";

/** Its value is a number for the check, and a text that cannot be read as a time is none. */
const QUESTION: TFormQuestion = {
  field_id: "effort",
  type: "number",
  label: { en: "", ar: "" },
  help: { en: "", ar: "" },
  required: false,
  options: [],
};

type Props = { issueId: string; compact: TCompact; disabled: boolean };

/** The time estimate of an item where it is shown, typed as "4h" or "1d 2h". */
export const EffortInput = observer(function EffortInput({ issueId, compact, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const { fieldValues } = useProjectZero();
  const id = useId();
  const { data, mutate } = useEffort(issueId);
  const say = useEffortText();
  const [saving, setSaving] = useState(false);
  if (!data) return null;
  const day = data.minutes_a_day;

  const save = async (minutes: number | null) => {
    setSaving(true);
    try {
      await mutate({ ...(await effortService.set(issueId, minutes)), minutes_a_day: day }, { revalidate: false });
      // Formulas may read it, and the workload does.
      fieldValues.invalidate();
      fieldValues.want(issueId);
      void refreshTime();
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
    }
    setSaving(false);
  };

  return (
    <TypedInput
      compact={compact}
      id={id}
      field={QUESTION}
      label={t("pz-effort:estimate")}
      language={currentLocale}
      disabled={disabled || saving}
      maxLength={40}
      placeholder={compact === "cell" ? undefined : t("pz-effort:add")}
      value={data.estimate === null ? null : say(data.estimate, day)}
      read={(typed) => {
        const minutes = parseEffort(typed, day);
        return minutes === null ? "?" : minutes ? String(minutes) : null;
      }}
      unreadable="not_a_time"
      onChange={(value) => void save(value === null ? null : Number(value))}
    />
  );
});

/** The row "Time estimate" of the Properties panel. Nothing for an item without one that the person cannot change. */
export function ProjectZeroEffortRow({ issueId, disabled }: { issueId: string; disabled: boolean }) {
  const { t } = useTranslation();
  const { data } = useEffort(issueId);
  if (!data || (disabled && data.estimate === null)) return null;
  return (
    <SidebarPropertyListItem icon={HourglassOutline} label={t("pz-effort:estimate")}>
      <EffortInput issueId={issueId} compact disabled={disabled} />
    </SidebarPropertyListItem>
  );
}
