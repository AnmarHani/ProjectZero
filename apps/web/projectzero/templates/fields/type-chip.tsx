// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Menu, MenuContent, MenuGroup, MenuItem, MenuLabel, MenuTrigger } from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { label } from "@/projectzero/i18n/label";
import type { TTemplateType } from "@/projectzero/services/task-types.service";
import type { TItem } from "../draft";
import { useCatalog } from "./catalog";

type Props = { value: TItem["type"]; onChange: (value: TItem["type"]) => void; disabled: boolean };
const groups = ["builtin", "department", "project"] as const;

export function TypeChip({ value, onChange, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const { types, project, loading } = useCatalog();
  const display = (one: TTemplateType) => label({ en: one.name_en, ar: one.name_ar }, currentLocale);
  const stored = value?.name || value?.key;
  const selected =
    stored &&
    types.find((one) =>
      value?.key
        ? value.key === one.key
        : [one.name_en, one.name_ar].some((text) => text.trim().toLowerCase() === stored.trim().toLowerCase())
    );
  const title = selected ? display(selected) : stored || t("pz-task-types:default");
  const missing = stored && project && !loading && !selected;
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-1.5">
      <Menu>
        <MenuTrigger
          disabled={disabled || !project || loading}
          render={
            <button
              type="button"
              className="max-w-full truncate rounded-sm bg-layer-2 px-2 py-1 text-body-xs-medium text-secondary enabled:hover:bg-layer-3"
            >
              <span className="sr-only">{t("pz-task-types:label")} </span>
              <bdi>{title}</bdi>
            </button>
          }
        />
        <MenuContent side="bottom" align="start">
          {groups.map((group) => {
            const rows = types.filter((one) => one.scope === group);
            if (!rows.length && group !== "builtin") return null;
            return (
              <MenuGroup key={group}>
                <MenuLabel>{t("pz-templates:fields." + group + (group === "project" ? "_types" : ""))}</MenuLabel>
                {group === "builtin" && (
                  <MenuItem label={t("pz-task-types:default")} onClick={() => onChange(undefined)} />
                )}
                {rows.map((one) => (
                  <MenuItem
                    key={one.id}
                    label={display(one)}
                    onClick={() => onChange(one.key ? { key: one.key } : { name: one.name_en || one.name_ar })}
                  />
                ))}
              </MenuGroup>
            );
          })}
        </MenuContent>
      </Menu>
      {missing && <span className="text-body-xs-regular text-secondary">{t("pz-templates:fields.missing")}</span>}
    </div>
  );
}
