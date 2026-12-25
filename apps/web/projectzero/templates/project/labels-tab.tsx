// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TTemplateLabel } from "../../services/template.service";
import { itemsOf } from "../draft";
import { Names, Row, Rows } from "./controls";
import type { Props } from "./controls";
import { changeLabel, defaultColor, editProject, rowKey, moveRow } from "./draft";

export function LabelsTab({ doc, change, readOnly }: Props) {
  const rows = doc.project?.labels ?? [];
  const replace = (labels: TTemplateLabel[]) => change((now) => editProject(now, { labels }));
  const used = new Set(itemsOf(doc).flatMap((item) => item.labels?.map((label) => label.name) ?? []));
  return (
    <Rows
      part="labels"
      count={rows.length}
      readOnly={readOnly}
      add={() => replace([...rows, { name: "", color: defaultColor }])}
    >
      {rows.map((row, index) => (
        <Row
          key={rowKey(row)}
          index={index}
          count={rows.length}
          name={row.name}
          readOnly={readOnly}
          inUse={used.has(row.name)}
          move={(by) => replace(moveRow(rows, index, by))}
          remove={() => replace(rows.filter((_, i) => i !== index))}
        >
          <Names row={row} readOnly={readOnly} set={(edit) => change((now) => changeLabel(now, index, edit))} />
        </Row>
      ))}
    </Rows>
  );
}
