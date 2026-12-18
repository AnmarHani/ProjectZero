// SPDX-License-Identifier: AGPL-3.0-only

import { OrgdeskCardTable } from "../card-table";
import type { TPoint, TSeries } from "../series";

/** The table kind: all groups, never cut. */
export function TableBody({ series, onPick }: { series: TSeries; onPick?: (point: TPoint) => void }) {
  return (
    <div className="size-full overflow-auto">
      <OrgdeskCardTable series={series} onPick={onPick} />
    </div>
  );
}
