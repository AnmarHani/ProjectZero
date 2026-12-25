// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TMeasure } from "../types";
import { Choice, Problem } from "./choice";
import type { TSourceKey } from "./source-keys";
import { COMBINE, CUSTOM_KEY_RE, FUNCTIONS } from "./spec";
import type { TCombineOp } from "./spec";

const COMBINE_GLYPHS: Record<TCombineOp, string> = { divide: "÷", subtract: "−", add: "+", multiply: "×" };

type MeasureProps = {
  index: 0 | 1;
  measure: TMeasure;
  measureKeys: TSourceKey[];
  fieldsReady: boolean;
  errors: Record<string, string>;
  onChange: (next: TMeasure) => void;
};

/** "How many", or "the average" of a field. */
export function MeasureChoice({ index, measure, measureKeys, fieldsReady, errors, onChange }: MeasureProps) {
  const { t } = useTranslation();
  const key = measure.fn === "count" ? "" : measure.key;
  const isKnown = measureKeys.some((item) => item.key === key);
  const isGone = fieldsReady && CUSTOM_KEY_RE.test(key) && !isKnown;
  const gone = isGone ? t("pz-dashboards:editor.problems.choose_another_field") : undefined;
  return (
    <div className="flex flex-col gap-2">
      <Choice
        label={t(index ? "pz-dashboards:editor.second" : "pz-dashboards:editor.calculate")}
        value={measure.fn}
        options={FUNCTIONS.map((id) => ({ id, label: t(`pz-dashboards:editor.fn.${id}`) }))}
        error={errors[`spec.measures.${index}.fn`]}
        onChange={(fn) => onChange(fn === "count" ? { fn } : { fn, key: isKnown ? key : (measureKeys[0]?.key ?? "") })}
      />
      {measure.fn !== "count" && (
        <div className="flex items-start gap-2">
          <span className="pt-1.5 text-body-xs-regular text-tertiary">{t("pz-dashboards:editor.of")}</span>
          <Choice
            hideLabel
            label={t("pz-dashboards:editor.field")}
            value={key}
            options={measureKeys.map((item) => ({ id: item.key, label: item.label }))}
            empty={gone}
            error={errors[`spec.measures.${index}.key`] || gone}
            onChange={(next) => onChange({ fn: measure.fn, key: next })}
          />
        </div>
      )}
    </div>
  );
}

type Props = Omit<MeasureProps, "index" | "measure" | "onChange"> & {
  measures: TMeasure[];
  combine: TCombineOp | null;
  onChange: (next: { measures: TMeasure[]; combine: TCombineOp | null }) => void;
};

/** A second value beside the first, or one calculated from both, such as finished ÷ all. */
export function SecondMeasure({ measures, combine, errors, onChange, ...rest }: Props) {
  const { t } = useTranslation();
  const [first, second] = measures;
  if (!second)
    return (
      <Button
        variant="secondary"
        size="md"
        stretch="full"
        icon={<Icon icon={AddOutline} />}
        label={t("pz-dashboards:editor.second_calculation")}
        onClick={() => onChange({ measures: [first, { fn: "count" }], combine: "divide" })}
      />
    );
  return (
    <div className="flex flex-col gap-2">
      <div
        role="group"
        aria-label={t("pz-dashboards:editor.combine_label")}
        data-pz-invalid={errors["spec.combine"] ? true : undefined}
        className="flex items-center gap-1"
      >
        {COMBINE.map((op) => (
          <button
            key={op}
            type="button"
            aria-pressed={combine === op}
            aria-label={t(`pz-dashboards:editor.combine.${op}`)}
            onClick={() => onChange({ measures, combine: op })}
            className={cn(
              "flex h-7 w-9 items-center justify-center rounded-md border text-body-sm-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-accent-strong",
              combine === op
                ? "border-accent-strong bg-accent-subtle text-primary"
                : "border-subtle bg-layer-1 text-secondary hover:bg-layer-transparent-hover"
            )}
          >
            <span aria-hidden="true">{COMBINE_GLYPHS[op]}</span>
          </button>
        ))}
        <span className="ms-auto">
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-dashboards:editor.remove_second")}
            onClick={() => onChange({ measures: [first], combine: null })}
          />
        </span>
      </div>
      <Problem text={errors["spec.combine"]} />
      <MeasureChoice
        {...rest}
        index={1}
        measure={second}
        errors={errors}
        onChange={(next) => onChange({ measures: [first, next], combine })}
      />
      <Problem text={errors["spec.measures"]} />
    </div>
  );
}
