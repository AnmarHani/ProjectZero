// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { idsOf } from "../types";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

/** One member of the project or several, or of the organization where there is no project. */
export function PersonInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description, projectId } = props;
  const { t } = useTranslation();
  const common = {
    ...pickerLook(compact),
    projectId,
    tooltip: compact ? { heading: label } : undefined,
    disabled,
  };
  return (
    <FieldFrame
      compact={compact}
      id={id}
      label={label}
      description={description}
      required={field.required}
      error={error}
    >
      {field.type === "people" ? (
        <MemberSelect
          {...common}
          multiple
          value={idsOf(value)}
          onChange={(userIds) => onChange(userIds.length > 0 ? userIds : null)}
          placeholder={t(compact ? "common.none" : "pz-fields:choose_people")}
          multipleLabel={(n) => t("pz-fields:people", { n })}
        />
      ) : (
        <MemberSelect
          {...common}
          value={typeof value === "string" ? value : null}
          onChange={(userId) => onChange(userId || null)}
          placeholder={t(compact ? "common.none" : "pz-fields:choose_person")}
          clearable={!field.required && !!value}
          clearLabel={t("common.none")}
        />
      )}
    </FieldFrame>
  );
}
