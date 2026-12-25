// SPDX-License-Identifier: AGPL-3.0-only

import type { TRequestDetail } from "../types";
import { REQUEST_BLOCKS } from "./blocks";
import type { TRequestColumn } from "./blocks";

type Props = {
  request: TRequestDetail;
  /** One of the two columns of the page. Without it, everything in one column. */
  column?: TRequestColumn;
};

/** One request, as the panel and the page show it. */
export function ProjectZeroRequestView({ request, column }: Props) {
  return (
    <div className="flex flex-col gap-6">
      {REQUEST_BLOCKS.filter(({ isAside }) => !column || !!isAside === (column === "aside")).map(
        ({ key, Component }) => (
          <Component key={key} request={request} column={column} />
        )
      )}
    </div>
  );
}
