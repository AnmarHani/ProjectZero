// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import type { TField } from "@/projectzero/fields/types";
import { FieldValueChip } from "@/projectzero/fields/value-chip";
import { label } from "@/projectzero/i18n/label";
import type { TPlannedItem } from "@/projectzero/services/template.service";

/** Resolve labels only from current target definitions. Never recover unavailable fields from the payload. */
export function PlanFields({ item, fields }: { item: TPlannedItem; fields: TField[] }) {
  const { t, currentLocale } = useTranslation();
  const rows = fields.filter((field) => field.can_edit && item.fields?.[field.id] != null);
  if (!item.type && !rows.length) return null;
  return (
    <dl className="mt-1 flex min-w-0 flex-col gap-1 text-body-xs-regular">
      {item.type && (
        <div className="flex flex-wrap gap-2">
          <dt className="text-secondary">{t("pz-task-types:label")}</dt>
          <dd>
            <bdi>{item.type.name}</bdi>
          </dd>
        </div>
      )}
      {rows.map((field) => (
        <div key={field.id} className="flex min-w-0 flex-wrap gap-2">
          <dt className="text-secondary">
            <bdi>{label(field.name, currentLocale)}</bdi>
          </dt>
          <dd className="min-w-0">
            <FieldValueChip field={field} value={item.fields?.[field.id]} />
          </dd>
        </div>
      ))}
    </dl>
  );
}
