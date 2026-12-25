// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import type { TTemplateView } from "../../services/template.service";
import { Row, Rows } from "./controls";
import type { Props } from "./controls";
import { editProject, updated, rowKey, viewFilters } from "./draft";

export function ViewsTab({ doc, change, readOnly }: Props) {
  const { t } = useTranslation();
  const rows = doc.project?.views ?? [];
  const replace = (views: TTemplateView[]) => change((now) => editProject(now, { views }));
  return (
    <Rows part="views" count={rows.length} readOnly={readOnly}>
      {rows.map((row, index) => {
        const chips = viewFilters(row, t);
        return (
          <Row
            key={rowKey(row)}
            count={rows.length}
            index={index}
            name={row.name}
            readOnly={readOnly}
            remove={() => replace(rows.filter((_, i) => i !== index))}
          >
            <InputField
              size="md"
              orientation="vertical"
              label={t("pz-templates:project_editor.view_name")}
              dir="auto"
              readOnly={readOnly}
              maxLength={255}
              value={row.name}
              onChange={(e) => replace(rows.map((v, i) => (i === index ? updated(v, { name: e.target.value }) : v)))}
            />
            <div className="flex flex-wrap gap-1 text-body-xs-regular text-secondary">
              {chips.length
                ? chips.map((chip) => (
                    <bdi className="max-w-full rounded-sm bg-layer-2 px-2 py-1 break-words" key={chip}>
                      {chip}
                    </bdi>
                  ))
                : t("pz-templates:project_editor.no_filters")}
            </div>
          </Row>
        );
      })}
    </Rows>
  );
}
