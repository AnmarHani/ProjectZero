// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { Tooltip } from "@makeplane/propel/components/tooltip";

type Props = { icon?: ReactNode; label: string; tooltip?: string };

/** Looks like a property in Plane's list, for one that cannot be changed there. */
export function Chip({ icon, label, tooltip = label }: Props) {
  return (
    <Tooltip label={tooltip}>
      <span className="inline-flex h-6 max-w-60 min-w-0 items-center gap-1 rounded-md border border-subtle-1 bg-layer-2 px-1.5 text-body-xs-regular text-secondary">
        {icon}
        <bdi className="truncate">{label}</bdi>
      </span>
    </Tooltip>
  );
}
