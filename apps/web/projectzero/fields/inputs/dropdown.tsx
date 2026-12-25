// SPDX-License-Identifier: AGPL-3.0-only

import { Swatch } from "@makeplane/propel/elements/swatch";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { offeredOptions, optionsOf } from "../format";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

type TChoice = { id: string; name: string; color?: string };

/** One option in a property row or a cell. In a form, a dropdown is Plane's `SelectField`. */
export function DropdownInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, language } = props;
  const { t } = useTranslation();
  const { variant, className } = pickerLook(compact);
  const asChoice = (option: (typeof field.options)[number]): TChoice => ({
    id: option.id,
    name: inLanguage(option.label, language),
    color: option.color,
  });
  const [chosen = null] = optionsOf(field.options, value).map(asChoice);

  return (
    <FieldFrame compact={compact} id={id} label={label} error={error}>
      <Select<TChoice>
        value={chosen}
        getValues={() => offeredOptions(field.options, value).map(asChoice)}
        onChange={(optionId) => onChange(optionId || null)}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.name}
        getOptionIcon={(option) => (option.color ? <Swatch fill={option.color} /> : undefined)}
        headerItems={field.required || !chosen ? undefined : [{ id: "", name: t("common.none") }]}
        pinSelected={false}
        placeholder={t("common.none")}
        disabled={disabled}
      >
        <Select.Trigger<TChoice>
          variant={variant}
          className={className}
          prependIcon={chosen?.color ? <Swatch fill={chosen.color} /> : undefined}
          tooltip={{ heading: label }}
        >
          <span className="min-w-0 grow truncate text-start">{chosen?.name ?? t("common.none")}</span>
        </Select.Trigger>
      </Select>
    </FieldFrame>
  );
}
