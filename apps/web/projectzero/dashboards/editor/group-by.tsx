// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import type { TCardSpec } from "../types";
import { Choice } from "./choice";
import type { TSourceKey } from "./source-keys";
import { BUCKETS, CUSTOM_KEY_RE } from "./spec";

type TGroupBy = NonNullable<TCardSpec["group_by"]>;
type Props = {
  value: TGroupBy;
  /** Dates only, for how something changes. Everything else, for how it splits. */
  groupKeys: TSourceKey[];
  fieldsReady: boolean;
  errors: Record<string, string>;
  onChange: (next: TGroupBy) => void;
};

/** What the values are split by. A date also needs the steps. */
export function GroupByChoice({ value, groupKeys, fieldsReady, errors, onChange }: Props) {
  const { t } = useTranslation();
  const selected = groupKeys.find((item) => item.key === value.key);
  const gone =
    fieldsReady && CUSTOM_KEY_RE.test(value.key) && !selected
      ? t("pz-dashboards:editor.problems.choose_another_field")
      : undefined;
  return (
    <>
      <Choice
        label={t(value.bucket ? "pz-dashboards:editor.by_date" : "pz-dashboards:editor.group_by")}
        value={value.key}
        options={groupKeys.map((item) => ({ id: item.key, label: item.label }))}
        empty={gone}
        error={errors["spec.group_by.key"] || errors["spec.group_by"] || gone}
        onChange={(key) => {
          const isDate = groupKeys.find((item) => item.key === key)?.isDate;
          onChange({ key, bucket: isDate ? (value.bucket ?? "week") : null });
        }}
      />
      {selected?.isDate && (
        <Choice
          label={t("pz-dashboards:editor.bucket")}
          value={value.bucket}
          options={BUCKETS.map((id) => ({ id, label: t(`pz-dashboards:editor.buckets.${id}`) }))}
          error={errors["spec.group_by.bucket"]}
          onChange={(bucket) => onChange({ key: value.key, bucket })}
        />
      )}
    </>
  );
}
