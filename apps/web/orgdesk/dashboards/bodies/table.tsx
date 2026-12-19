// SPDX-License-Identifier: AGPL-3.0-only

import { OrgdeskCardTable } from "../card-table";
import type { TTablePick } from "../card-table";
import type { TSeries } from "../series";

/** The table kind: all groups, never cut. */
export function TableBody({ series, onPick }: { series: TSeries; onPick?: TTablePick }) {
  return (
    <div className="size-full overflow-auto">
      <OrgdeskCardTable series={series} onPick={onPick} />
    </div>
  );
}
