// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { CycleHeader } from "../cycle/cycle-header";
import { Row, Rows } from "./controls";
import type { Props } from "./controls";
import { addPart, moveRow, references, partsWithout } from "./draft";

export function CyclesTab(props: Props) {
  const { doc, change, readOnly } = props;
  const used = references(doc).cycles;
  const rows = doc.cycles ?? [];
  return (
    <Rows part="cycles" count={rows.length} readOnly={readOnly} add={() => change((now) => addPart(now, "cycles"))}>
      {rows.map((row, index) => (
        <Row
          key={row.n}
          count={rows.length}
          index={index}
          readOnly={readOnly}
          name={row.name}
          inUse={used.has(row.n)}
          move={(by) => change((now) => ({ ...now, cycles: moveRow(rows, index, by) }))}
          remove={() => change((now) => partsWithout(now, "cycles", row.n))}
        >
          <CycleHeader {...props} cycle={row} />
        </Row>
      ))}
    </Rows>
  );
}
