// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Icon } from "@makeplane/propel/components/icon";
import { useTranslation } from "@plane/i18n";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import { label } from "@/projectzero/i18n/label";
import type { TPayload } from "@/projectzero/services/template.service";
import type { TItem } from "../draft";
import { useCatalog } from "./catalog";
import { bind, bindingOf, makeVariable } from "./fits";
import { FieldSource } from "./field-source";
import { isFileType } from "@/projectzero/fields/types";

type Props = { doc: TPayload; item: TItem; readOnly: boolean; change: (edit: (now: TPayload) => TPayload) => void };

/** For work items, field definitions are inherited at the project. Type-scoped request fields do not apply. */
export function FieldRows({ doc, item, readOnly, change }: Props) {
  const { t, currentLocale } = useTranslation();
  const { fields, project } = useCatalog();
  if (!project || !fields.length) return null;
  return (
    <section className="flex min-w-0 flex-col gap-2">
      <h4 className="text-body-sm-medium">{t("pz-templates:fields.heading")}</h4>
      {fields.map((field) => {
        const name = label(field.name, currentLocale);
        const read =
          field.type === "formula"
            ? "calculated"
            : !field.can_edit
              ? "read_only"
              : field.type === "relation" || isFileType(field.type)
                ? "after_creation"
                : null;
        return (
          <div
            key={project + field.id}
            className="flex min-w-0 flex-col gap-1.5 border-t border-subtle pt-2"
            role="group"
            aria-label={name}
          >
            <div className="flex min-w-0 items-center gap-1.5 text-body-xs-medium text-secondary">
              <Icon icon={FIELD_ICONS[field.type]} size="sm" tint="tertiary" />
              <bdi className="break-words">
                {name}
                {field.required && " *"}
              </bdi>
              {field.config.currency && <bdi>{field.config.currency}</bdi>}
            </div>
            {read ? (
              <span className="text-body-xs-regular text-secondary">{t("pz-templates:fields." + read)}</span>
            ) : (
              <FieldSource
                field={field}
                n={item.n}
                doc={doc}
                projectId={project}
                disabled={readOnly}
                binding={bindingOf(item.fields?.[field.id])}
                onChange={(value) => change((now) => bind(now, item.n, field.id, value))}
                onMake={() => change((now) => makeVariable(now, item.n, field))}
              />
            )}
          </div>
        );
      })}
    </section>
  );
}
