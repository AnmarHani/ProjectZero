// SPDX-License-Identifier: AGPL-3.0-only

import { InputField } from "@makeplane/propel/components/input-field";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TCardSpec, TTaskColumn } from "../types";
import { Choice, Problem } from "./choice";
import type { TSourceKey } from "./source-keys";
import { LIST_COLUMNS, LIST_SORTS } from "./spec";

type Props = {
  kind: "calendar" | "task_list";
  dates: TSourceKey[];
  spec: TCardSpec;
  errors: Record<string, string>;
  onChange: (patch: Partial<TCardSpec>) => void;
};

export function RecordSettings({ kind, dates, spec, errors, onChange }: Props) {
  const { t } = useTranslation();
  if (kind === "calendar")
    return (
      <Choice
        label={t("pz-dashboards:widgets.date")}
        value={spec.date_key}
        options={dates.map(({ key, label }) => ({ id: key, label }))}
        error={errors["spec.date_key"]}
        onChange={(date_key) => onChange({ date_key })}
      />
    );
  const columns = t("pz-dashboards:widgets.columns");
  return (
    <>
      <Choice
        label={t("pz-dashboards:widgets.sort")}
        value={spec.sort}
        options={LIST_SORTS.map((id) => ({ id, label: t(`pz-dashboards:widgets.order.${id}`) }))}
        error={errors["spec.sort"]}
        onChange={(sort) => onChange({ sort })}
      />
      <fieldset className="min-w-0" data-pz-invalid={errors["spec.columns"] ? true : undefined}>
        <legend className="mb-1 text-body-xs-medium text-secondary">{columns}</legend>
        <Select<TTaskColumn>
          multiple
          valueIds={spec.columns ?? []}
          getValues={() => [...LIST_COLUMNS]}
          getOptionValue={(id) => id}
          getOptionLabel={(id) => t(`pz-dashboards:widgets.column.${id}`)}
          placeholder={columns}
          onChange={(ids) => onChange({ columns: LIST_COLUMNS.filter((key) => ids.includes(key)) })}
        >
          <Select.Trigger variant="select-md" className="w-full min-w-0">
            <Select.Value />
          </Select.Trigger>
        </Select>
        <Problem text={errors["spec.columns"]} />
      </fieldset>
    </>
  );
}

type NumberProps = {
  label: string;
  value: number | null | undefined;
  range?: readonly [number, number];
  error?: string;
  onChange: (value: number | undefined) => void;
};

/** A whole number between two others, or any number. An empty field is wrong only when it is saved. */
export const NumberSetting = ({ label, value, range, error, onChange }: NumberProps) => (
  <div data-pz-invalid={error ? true : undefined}>
    <InputField
      type="number"
      size="md"
      orientation="vertical"
      label={label}
      min={range?.[0]}
      max={range?.[1]}
      step={range ? 1 : "any"}
      value={value ?? ""}
      error={error || undefined}
      onChange={(event) => onChange(event.target.value ? Number(event.target.value) : undefined)}
    />
  </div>
);
