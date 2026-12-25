// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import type { TTemplateState } from "../../services/template.service";
import { itemsOf } from "../draft";
import { Names, Row, Rows } from "./controls";
import type { Props } from "./controls";
import { changeState, defaultColor, editProject, groups, rowKey, moveRow, withoutState } from "./draft";

export function StatesTab({ doc, change, readOnly }: Props) {
  const { t } = useTranslation();
  const rows = doc.project?.states ?? [];
  const replace = (states: TTemplateState[]) => change((now) => editProject(now, { states }));
  const used = new Set(itemsOf(doc).map((item) => item.state?.name));
  return (
    <>
      <p className="text-body-sm-regular text-secondary">{t("pz-templates:project_editor.fallback")}</p>
      <Rows
        part="states"
        count={rows.length}
        readOnly={readOnly}
        add={() => replace([...rows, { group: "unstarted", default: !rows.length, name: "", color: defaultColor }])}
      >
        {rows.map((row, index) => {
          const set = (edit: Partial<TTemplateState>) => change((now) => changeState(now, index, edit));
          return (
            <Row
              key={rowKey(row)}
              index={index}
              count={rows.length}
              name={row.name}
              readOnly={readOnly}
              inUse={used.has(row.name)}
              move={(by) => replace(moveRow(rows, index, by))}
              remove={() => replace(withoutState(rows, index))}
            >
              <Names row={row} readOnly={readOnly} set={set} />
              <div className="flex flex-wrap items-end gap-3">
                <SelectField<TTemplateState["group"]>
                  size="md"
                  width="fit"
                  disabled={readOnly}
                  label={t("pz-templates:editor.properties.group")}
                  value={row.group}
                  options={groups.map((group) => ({ value: group, label: t("pz-filters:state_group." + group) }))}
                  onValueChange={(group) => group && set({ group })}
                />
                <CheckboxField
                  size="lg"
                  disabled={readOnly || !!row.default}
                  checked={!!row.default}
                  label={t("pz-templates:project_editor.default")}
                  onCheckedChange={() => set({ default: true })}
                />
              </div>
            </Row>
          );
        })}
      </Rows>
    </>
  );
}
