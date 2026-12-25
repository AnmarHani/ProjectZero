// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { BuildingOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TDepartmentValue } from "../types";
import { useKnownDepartments } from "../use-known-departments";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

const NONE: TDepartmentValue = { id: "", name: "" };

/** One of the departments that the person may know by name. */
export function DepartmentInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description } = props;
  const { t } = useTranslation();
  const { data, mutate } = useKnownDepartments(!disabled);
  const { variant, className } = pickerLook(compact);
  const placeholder = t(compact ? "common.none" : "pz-fields:choose_department");
  // Settings that only keep an ID, such as those of an automation, find its name here.
  const heldId =
    typeof value === "string" ? value : value && typeof value === "object" && "id" in value ? value.id : "";
  const held = value && typeof value === "object" && "name" in value ? value.name : "";
  const name = held || (data?.find((one) => one.id === heldId)?.label ?? "");

  const find = async ({ search = "" }: { search?: string }) => {
    const query = search.trim().toLowerCase();
    const known = data ?? (await mutate()) ?? [];
    const results = known.map((one): TDepartmentValue => ({ id: one.id, name: one.label }));
    return { results: results.filter((one) => one.name.toLowerCase().includes(query)) };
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
      <Select<TDepartmentValue>
        infinite
        value={heldId ? { id: heldId, name } : null}
        getValues={find}
        getOptionValue={(one) => one.id}
        getOptionLabel={(one) => one.name || t("common.none")}
        headerItems={field.required || !heldId ? undefined : [NONE]}
        onChange={(chosenId) => {
          const chosen = data?.find((one) => one.id === chosenId);
          onChange(chosen ? { id: chosen.id, name: chosen.label } : null);
        }}
        placeholder={placeholder}
        disabled={disabled}
      >
        <Select.Trigger<TDepartmentValue>
          variant={variant}
          className={className}
          prependIcon={heldId || !compact ? <Icon icon={BuildingOutline} /> : undefined}
          tooltip={compact ? { heading: label } : undefined}
        >
          <span className="min-w-0 grow truncate text-start">
            <bdi>{name || placeholder}</bdi>
          </span>
        </Select.Trigger>
      </Select>
    </FieldFrame>
  );
}
