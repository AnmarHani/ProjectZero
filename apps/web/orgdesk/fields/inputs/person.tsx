// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

/** One member of the project, or of the organization where there is no project. */
export function PersonInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description, projectId } = props;
  const { t } = useTranslation();
  return (
    <FieldFrame
      compact={compact}
      id={id}
      label={label}
      description={description}
      required={field.required}
      error={error}
    >
      <MemberSelect
        {...pickerLook(compact)}
        projectId={projectId}
        value={typeof value === "string" ? value : null}
        onChange={(userId) => onChange(userId || null)}
        placeholder={t(compact ? "common.none" : "od-fields:choose_person")}
        clearable={!field.required && !!value}
        clearLabel={t("common.none")}
        tooltip={compact ? { heading: label } : undefined}
        disabled={disabled}
      />
    </FieldFrame>
  );
}
