/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { CalendarOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { getDate, renderFormattedPayloadDate } from "@plane/utils";
import type { TPayload, TRuleAsk } from "@/projectzero/services/template.service";
import type { RuleSentence } from "./use-rule-check";
import { RuleInput } from "../editor/rule-input";
import { anchorsOf } from "./anchors";
import { dayCount, fromRule, startRule, toRule, units } from "./picker";
import type { PickerValue } from "./picker";

type Props = {
  label: string;
  value: string;
  onChange: (next: string) => void;
  doc?: TPayload;
  item?: number;
  anchors?: ReturnType<typeof anchorsOf>;
  sample?: TRuleAsk["sample"];
  onSentence?: (value: RuleSentence) => void;
  disabled?: boolean;
};
const modes = ["none", "fixed", "calculate"] as const;
const modeOf = (value: string) => (!value ? "none" : /^\d{4}-\d{2}-\d{2}$/.test(value) ? "fixed" : "calculate");

export function DateRuleControl({ label, value, onChange, doc, item, anchors, sample, onSentence, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const [mode, setMode] = useState<(typeof modes)[number]>(() => modeOf(value));
  const [local, setLocal] = useState<PickerValue>(() => fromRule(value) ?? startRule);
  const [digits, setDigits] = useState(String(local.n));
  const current = fromRule(value);
  const options = anchors ?? anchorsOf(doc, item, currentLocale);
  const showPickers = current && options.some((option) => option.value === current.anchor);
  const copy = (key: string) => t("pz-templates:editor.date_rule." + key);
  useEffect(() => {
    const parsed = fromRule(value);
    if (value) setMode(modeOf(value));
    if (!parsed) return;
    setLocal((now) => (toRule(now) === value ? now : parsed));
    setDigits((now) => (dayCount(now) === parsed.n ? now : String(parsed.n)));
  }, [value]);
  const apply = (changes: Partial<PickerValue>) => {
    const next = { ...local, ...changes };
    setLocal(next);
    onChange(toRule(next));
  };
  const select = (next: typeof mode) => {
    if (next === mode) return;
    setMode(next);
    onChange(next === "none" ? "" : next === "fixed" ? (renderFormattedPayloadDate(new Date()) ?? "") : toRule(local));
  };
  return (
    <fieldset
      className="@container flex min-w-0 flex-col gap-2 rounded-md border border-subtle bg-surface-1 p-2"
      disabled={disabled}
    >
      <legend className="px-1 text-body-xs-medium text-secondary">{label}</legend>
      <div className="flex flex-wrap rounded-sm bg-layer-2 p-0.5" role="group" aria-label={label}>
        {modes.map((key) => (
          <button
            type="button"
            key={key}
            className="aria-pressed:shadow-sm min-h-7 flex-1 rounded-sm px-2 py-1 text-body-xs-medium text-secondary hover:text-primary aria-pressed:bg-surface-1 aria-pressed:text-primary"
            aria-pressed={mode === key}
            onClick={() => select(key)}
          >
            {copy(key)}
          </button>
        ))}
      </div>
      {mode === "fixed" && (
        <DateSelect
          value={getDate(value) ?? null}
          onChange={(date) => {
            const fixed = renderFormattedPayloadDate(date) ?? "";
            if (!fixed) setMode("none");
            onChange(fixed);
          }}
          placeholder={label}
          icon={<CalendarOutline />}
          variant="select-lg"
          className="w-full"
          disabled={disabled}
        />
      )}
      {mode === "calculate" && (
        <>
          {showPickers && (
            <div className="flex min-w-0 flex-col gap-2">
              <div className="grid min-w-0 grid-cols-[4rem_minmax(0,1fr)] items-end gap-2">
                <InputField
                  label={copy("count")}
                  type="text"
                  dir="ltr"
                  inputMode="numeric"
                  size="md"
                  orientation="vertical"
                  value={digits}
                  onChange={(event) => {
                    const raw = event.target.value;
                    const n = dayCount(raw);
                    if (n !== null || raw === "") {
                      setDigits(raw);
                      if (n !== null) apply({ n });
                    }
                  }}
                  onBlur={() => setDigits(String(local.n))}
                />
                <SelectField
                  width="fit"
                  size="md"
                  label={copy("unit")}
                  value={local.unit}
                  onValueChange={(unit) => unit && apply({ unit })}
                  options={units.map((unit) => ({
                    value: unit,
                    label: t("pz-templates:editor.date_rule." + unit.replace(" ", "_"), { count: local.n }),
                  }))}
                />
              </div>
              <SelectField
                width="fit"
                size="md"
                label={copy("direction")}
                value={local.direction}
                onValueChange={(direction) => direction && apply({ direction })}
                options={(["before", "after"] as const).map((choice) => ({ value: choice, label: copy(choice) }))}
              />
              <SelectField
                width="fit"
                size="md"
                label={copy("anchor")}
                value={local.anchor}
                onValueChange={(anchor) => anchor && apply({ anchor })}
                options={options.map(({ value: key, part, name }) => ({
                  value: key,
                  label: part === "variable" ? name : copy(part) + (name ? " · " + name : ""),
                }))}
              />
              <SelectField
                width="fit"
                size="md"
                label={copy("day_off")}
                value={local.dayOff}
                onValueChange={(dayOff) => dayOff && apply({ dayOff })}
                options={(["keep", "next", "previous"] as const).map((choice) => ({
                  value: choice,
                  label: copy(choice),
                }))}
              />
            </div>
          )}
          <RuleInput
            label={label + " · " + copy("rule")}
            value={value}
            doc={doc}
            sample={sample}
            resultText={sample ? (date) => t("pz-templates:editor.date_rule.result", { date }) : undefined}
            onSentence={onSentence}
            disabled={disabled}
            onChange={onChange}
          />
        </>
      )}
    </fieldset>
  );
}
