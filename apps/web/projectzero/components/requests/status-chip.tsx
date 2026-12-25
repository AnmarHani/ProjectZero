// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType, SVGProps } from "react";
import {
  BlockingOutline,
  CheckDoneOutline,
  CircleDashedOutline,
  CircleOutline,
  CloseCircleOutline,
  HourglassOutline,
  PauseOutline,
  StartedGroupIcon,
  TickCircleOutline,
  UndoOutline,
} from "@makeplane/propel/icons";
import { cn } from "@plane/utils";
import { Chip } from "./chip";
import type { TRequestRow, TRequestStatus } from "./types";

export type TLook = { icon: ComponentType<SVGProps<SVGSVGElement>>; color: string };

export const STATUS_LOOKS: Record<TRequestStatus, TLook> = {
  draft: { icon: CircleDashedOutline, color: "text-label-grey-icon" },
  waiting_for_approval: { icon: HourglassOutline, color: "text-label-yellow-icon" },
  changes_requested: { icon: UndoOutline, color: "text-label-orange-icon rtl:-scale-x-100" },
  open: { icon: CircleOutline, color: "text-label-indigo-icon" },
  in_progress: { icon: StartedGroupIcon, color: "text-label-indigo-icon" },
  waiting_for_requester: { icon: PauseOutline, color: "text-label-orange-icon" },
  resolved: { icon: TickCircleOutline, color: "text-label-emerald-icon" },
  closed: { icon: CheckDoneOutline, color: "text-label-grey-icon" },
  rejected: { icon: CloseCircleOutline, color: "text-label-crimson-icon" },
  cancelled: { icon: BlockingOutline, color: "text-label-grey-icon" },
};

export function RequestStatusIcon({ status, className }: { status: TRequestStatus; className?: string }) {
  const { icon: Glyph, color } = STATUS_LOOKS[status];
  return <Glyph aria-hidden="true" className={cn("size-3.5 shrink-0", color, className)} />;
}

/** The status in words, with the icon and the colour it has everywhere. */
export function ProjectZeroStatusChip({ status }: { status: TRequestRow["pz"]["status"] }) {
  return <Chip icon={<RequestStatusIcon status={status.standard} />} label={status.phrase} />;
}
