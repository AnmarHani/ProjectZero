/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import type { TCardSpec } from "../types";
import { Choice } from "./choice";
import { BUILTIN_DATES } from "./spec";
import type { TSource } from "./spec";

type Props = {
  source: TSource;
  value: TCardSpec["compare"];
  error?: string;
  onChange: (value: TCardSpec["compare"]) => void;
};
const DAYS = [7, 30, 90] as const;

export function ComparisonSettings({ source, value, error, onChange }: Props) {
  const { t } = useTranslation();
  return (
    <>
      <Choice
        label={t("pz-dashboards:comparison.label")}
        value={value ? String(value.days) : "off"}
        options={["off", ...DAYS.map(String)].map((id) => ({ id, label: t(`pz-dashboards:comparison.${id}`) }))}
        error={error}
        onChange={(id) => {
          const days = DAYS.find((each) => String(each) === id);
          onChange(days && { days, date_key: value?.date_key ?? BUILTIN_DATES[source][0] });
        }}
      />
      {value && (
        <Choice
          label={t("pz-dashboards:comparison.date")}
          value={value.date_key}
          options={BUILTIN_DATES[source].map((id) => ({ id, label: t(`pz-dashboards:editor.keys.${id}`) }))}
          hint={t("pz-dashboards:comparison.hint")}
          onChange={(date_key) => onChange({ ...value, date_key })}
        />
      )}
    </>
  );
}
