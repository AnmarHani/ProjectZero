// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { dropTargetForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { BRAND, OTHER } from "@/projectzero/dashboards/colors";
import { hoursText } from "./plan";
import { DRAGGED } from "./task-row";
import type { TDragged } from "./task-row";
import type { TCell } from "./workload.service";

type Props = {
  cell: TCell;
  /** The person and the day, for whoever does not see the table. */
  name: string;
  isToday: boolean;
  isOpen: boolean;
  onToggle: () => void;
  onDrop: (dragged: TDragged) => void;
};

/** What a person has to do in a day or a week, against the hours they have. Too much says so in words as well. */
export function LoadCell({ cell, name, isToday, isOpen, onToggle, onDrop }: Props) {
  const { t, currentLocale } = useTranslation();
  const target = useRef<HTMLTableCellElement>(null);
  const [isOver, setIsOver] = useState(false);
  const { available, planned, other } = cell;
  const load = planned + other;
  const over = load - available;
  const hours = (minutes: number) => hoursText(minutes, currentLocale);
  const scale = Math.max(load, available, 1);
  const width = (minutes: number) => `${(minutes / scale) * 100}%`;
  const tooMuch = over > 0 && t("pz-workload:cell.over", { hours: hours(over) });

  useEffect(() => {
    if (!target.current) return;
    return dropTargetForElements({
      element: target.current,
      canDrop: ({ source }) => source.data.type === DRAGGED,
      onDragEnter: () => setIsOver(true),
      onDragLeave: () => setIsOver(false),
      onDrop: ({ source }) => {
        setIsOver(false);
        onDrop(source.data as TDragged);
      },
    });
  }, [onDrop]);

  return (
    <td ref={target} className={cn("h-px min-w-19 border-t border-subtle p-0.5", isOver && "bg-accent-subtle")}>
      <button
        type="button"
        disabled={!load}
        aria-expanded={load ? isOpen : undefined}
        aria-label={[
          name,
          t("pz-workload:cell.of", { planned: hours(load), available: hours(available) }),
          tooMuch,
          other > 0 && t("pz-workload:cell.other", { hours: hours(other) }),
        ]
          .filter(Boolean)
          .join(", ")}
        onClick={onToggle}
        className={cn(
          "flex size-full min-h-12 flex-col gap-1 rounded-md px-1.5 py-1 text-start text-body-xs-regular tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-accent-strong enabled:hover:bg-layer-transparent-hover",
          !available && !load && "bg-layer-1",
          tooMuch && "bg-danger-subtle",
          isToday && "ring-1 ring-accent-subtle",
          isOpen && "ring-2 ring-accent-strong"
        )}
      >
        {load || available ? (
          <>
            <span className="whitespace-nowrap text-tertiary [unicode-bidi:isolate]">
              <span className={cn(load && "text-body-xs-medium text-primary")}>{hours(load)}</span>
              {` / ${hours(available)}`}
            </span>
            <span aria-hidden className="relative flex h-1.5 w-full overflow-hidden rounded-xs bg-layer-3">
              <span style={{ width: width(planned), backgroundColor: tooMuch ? "var(--bg-danger-primary)" : BRAND }} />
              <span style={{ width: width(other), backgroundColor: OTHER }} />
            </span>
            {tooMuch && <span className="text-caption-sm-medium text-danger-primary">{tooMuch}</span>}
          </>
        ) : (
          <span className="text-caption-sm-regular text-tertiary">{t("pz-workload:cell.off")}</span>
        )}
      </button>
    </td>
  );
}
