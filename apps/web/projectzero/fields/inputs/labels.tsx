// SPDX-License-Identifier: AGPL-3.0-only

import { LabelSelect } from "@plane/blocks/property-select";
import type { LabelOption } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { offeredOptions, optionsOf } from "../format";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

/** Several options, drawn as Plane draws the labels of a work item. */
export function LabelsInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description, language } = props;
  const { t } = useTranslation();
  const asLabel = (option: (typeof field.options)[number]): LabelOption => ({
    id: option.id,
    name: inLanguage(option.label, language),
    color: option.color ?? "",
  });
  const find = async ({ search = "" }: { search?: string }) => {
    const query = search.trim().toLowerCase();
    const results = offeredOptions(field.options, value).map(asLabel);
    return { results: results.filter(({ name }) => name.toLowerCase().includes(query)) };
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
      <LabelSelect
        {...pickerLook(compact)}
        value={optionsOf(field.options, value).map(asLabel)}
        getValues={find}
        onChange={(ids) => onChange(ids.length > 0 ? ids : null)}
        placeholder={t(compact ? "common.none" : "pz-fields:choose_labels")}
        searchPlaceholder={t("common.search.label")}
        tooltip={compact ? { heading: label } : undefined}
        showEmptyIcon={false}
        disabled={disabled}
      />
    </FieldFrame>
  );
}
