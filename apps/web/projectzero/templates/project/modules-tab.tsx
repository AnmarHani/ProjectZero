// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { SelectField } from "@makeplane/propel/components/select-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import type { TModuleDraft, TModuleStatus } from "../../services/template.service";
import { DateRuleControl } from "../dates/date-rule-control";
import { VariableText } from "../editor/variable-text";
import { Lead, Row, Rows } from "./controls";
import type { Props } from "./controls";
import { addPart, moveRow, references, partsWithout } from "./draft";

const statuses: TModuleStatus[] = ["backlog", "planned", "in-progress", "paused", "completed", "cancelled"];

export function ModulesTab({ doc, change, readOnly, onNew, sample }: Props) {
  const { t } = useTranslation();
  const used = references(doc).modules;
  const rows = doc.modules ?? [];
  return (
    <Rows part="modules" count={rows.length} readOnly={readOnly} add={() => change((now) => addPart(now, "modules"))}>
      {rows.map((row, index) => {
        const set = (edit: Partial<TModuleDraft>) =>
          change((now) => ({
            ...now,
            modules: now.modules?.map((one) => (one.n === row.n ? { ...one, ...edit } : one)),
          }));
        return (
          <Row
            key={row.n}
            count={rows.length}
            index={index}
            readOnly={readOnly}
            name={row.name}
            inUse={used.has(row.n)}
            move={(by) => change((now) => ({ ...now, modules: moveRow(rows, index, by) }))}
            remove={() => change((now) => partsWithout(now, "modules", row.n))}
          >
            <div className="rounded-md border border-subtle">
              <VariableText
                id={"pz-module-name-" + row.n}
                label={t("pz-templates:project_editor.module_name")}
                variables={doc.variables}
                value={row.name}
                readOnly={readOnly}
                onNew={onNew}
                onChange={(name) => set({ name })}
              />
            </div>
            <TextAreaField
              size="lg"
              label={t("pz-templates:editor.properties.description")}
              value={row.description ?? ""}
              maxLength={5000}
              dir="auto"
              readOnly={readOnly}
              onChange={(e) => set({ description: e.target.value })}
            />
            <div className="flex flex-wrap gap-3">
              <SelectField<TModuleStatus>
                size="md"
                width="fit"
                label={t("pz-templates:project_editor.module_status")}
                disabled={readOnly}
                value={row.status ?? "backlog"}
                options={statuses.map((value) => ({ value, label: t("pz-templates:project_editor.status." + value) }))}
                onValueChange={(status) => status && set({ status })}
              />
              <Lead doc={doc} readOnly={readOnly} value={row.lead} set={(lead) => set({ lead })} />
            </div>
            <div className="grid min-w-0 grid-cols-1 gap-2 @[640px]:grid-cols-2">
              {(["start", "due"] as const).map((part) => (
                <DateRuleControl
                  key={part}
                  disabled={readOnly}
                  doc={doc}
                  sample={sample}
                  label={t("pz-templates:editor." + part)}
                  value={row[part] ?? ""}
                  onChange={(next) => set({ [part]: next || null })}
                />
              ))}
            </div>
          </Row>
        );
      })}
    </Rows>
  );
}
