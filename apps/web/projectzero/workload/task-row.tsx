// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { draggable } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { dayLabel } from "./plan";
import type { TTask } from "./workload.service";

export const DRAGGED = "WORKLOAD_TASK";
export type TDragged = { type: typeof DRAGGED; task: TTask; person: string; date: string };

type Props = {
  task: TTask;
  /** The cell that it is shown in, from which it can be dragged to another. */
  from?: { person: string; date: string };
  children: ReactNode;
};

/** A work item under a cell or in one of the lists below the table. */
export function TaskRow({ task, from, children }: Props) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const row = useRef<HTMLLIElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const key = `${task.project_identifier}-${task.sequence_id}`;
  const canDrag = !!from && task.can_change;

  useEffect(() => {
    if (!row.current || !from || !canDrag) return;
    return draggable({
      element: row.current,
      getInitialData: (): TDragged => ({ type: DRAGGED, task, ...from }),
      onDragStart: () => setIsDragging(true),
      onDrop: () => setIsDragging(false),
    });
  }, [task, from, canDrag]);

  const day = (iso: string) => dayLabel(iso, currentLocale);
  const dates = task.target_date
    ? task.start_date
      ? t("pz-workload:task.from_to", { start: day(task.start_date), due: day(task.target_date) })
      : t("pz-workload:task.due", { due: day(task.target_date) })
    : t("pz-workload:task.no_date");

  return (
    <li
      ref={row}
      className={cn(
        "flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-subtle bg-surface-1 px-3 py-1.5 text-body-xs-regular",
        canDrag && "cursor-grab",
        isDragging && "opacity-50"
      )}
    >
      <Link
        href={`/${workspaceSlug}/browse/${key}/`}
        draggable={false}
        className="flex min-w-0 flex-1 basis-48 items-center gap-2 rounded-xs text-primary outline-none hover:text-accent-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
      >
        <bdi dir="ltr" className="shrink-0 text-tertiary">
          {key}
        </bdi>
        <bdi className="truncate">{task.name}</bdi>
      </Link>
      <span className="text-secondary">{dates}</span>
      {children}
    </li>
  );
}
