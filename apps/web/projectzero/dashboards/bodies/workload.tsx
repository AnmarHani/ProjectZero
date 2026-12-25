// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { WarningTriangleOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { BRAND } from "../colors";
import { formatValue } from "../series";
import type { TCardResult, TWorkloadRow } from "../types";
import { ROW } from "./parts";

type TCell = TWorkloadRow["cells"][number];
type Props = { result: TCardResult; onPick?: (key: string, name: string) => void };

/** Each person by week, against what fits into the working days. Too much says so in words, not only in red. */
export function WorkloadBody({ result, onPick }: Props) {
  const { t, currentLocale } = useTranslation();
  const { weeks = [], people = [], unit, undated, unestimated } = result;
  const day = new Intl.DateTimeFormat(currentLocale, {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
    calendar: "gregory",
    numberingSystem: "latn",
  });
  const nameOf = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));
  const read = (value: string | null) => formatValue(value, null, currentLocale);
  // Bars of one week compare with those of another, so the longest load of all fills the track.
  const most = Math.max(
    1,
    ...people.flatMap(({ cells }) => cells.flatMap((cell) => [Number(cell.value), Number(cell.limit ?? 0)]))
  );
  return (
    <div className="flex size-full flex-col">
      <div className="vertical-scrollbar min-h-0 flex-1 overflow-auto">
        <table className="w-full border-separate border-spacing-0 text-start">
          <thead>
            <tr className="text-caption-md-regular text-tertiary">
              <th scope="col" className="sticky top-0 z-10 w-1/5 min-w-28 bg-surface-1 pb-1 text-start font-regular">
                {t(unit === "hours" ? "pz-dashboards:workload.hours" : "pz-dashboards:workload.tasks")}
              </th>
              {weeks.map((week) => (
                <th
                  key={week.from}
                  scope="col"
                  className="sticky top-0 z-10 min-w-24 bg-surface-1 px-1.5 pb-1 text-start font-regular whitespace-nowrap"
                >
                  {t("pz-dashboards:workload.week", { date: nameOf(week.from) })}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {people.map((person) => (
              <tr key={person.key ?? "nobody"}>
                <th
                  scope="row"
                  className="border-t border-subtle py-1 pe-2 text-start text-body-xs-medium text-primary"
                >
                  <bdi className="line-clamp-2 leading-tight [overflow-wrap:anywhere]">{person.label}</bdi>
                </th>
                {person.cells.map((cell) => (
                  <td key={cell.week} className="border-t border-subtle p-0.5">
                    <Load
                      cell={cell}
                      most={most}
                      read={read}
                      onPick={
                        onPick && Number(cell.value) > 0
                          ? () => onPick(`${person.key}|${cell.week}`, `${person.label}, ${nameOf(cell.week)}`)
                          : undefined
                      }
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {(result.more || !!undated || !!unestimated) && (
        <p className="flex shrink-0 flex-wrap gap-x-4 pt-1.5 text-caption-md-regular text-tertiary">
          {result.more && <span>{t("pz-dashboards:workload.more")}</span>}
          {!!undated && <span>{t("pz-dashboards:timeline.undated", { count: undated })}</span>}
          {!!unestimated && <span>{t("pz-dashboards:workload.unestimated", { count: unestimated })}</span>}
        </p>
      )}
    </div>
  );
}

function Load({
  cell,
  most,
  read,
  onPick,
}: {
  cell: TCell;
  most: number;
  read: (value: string | null) => string;
  onPick?: () => void;
}) {
  const { t } = useTranslation();
  const value = Number(cell.value);
  const limit = cell.limit === null ? null : Number(cell.limit);
  const width = (amount: number) => `${(amount / most) * 100}%`;
  return (
    <button
      type="button"
      disabled={!onPick}
      onClick={onPick}
      className={cn(ROW, "flex w-full flex-col gap-1 px-1 py-1", cell.over && "bg-danger-subtle")}
    >
      <span className="flex w-full items-center gap-1 whitespace-nowrap tabular-nums">
        <span className={value ? "font-medium" : "text-tertiary"}>
          {limit === null
            ? read(cell.value)
            : t("pz-dashboards:card.progress", { value: read(cell.value), target: read(cell.limit) })}
        </span>
        {cell.over && (
          <span className="ms-auto flex items-center gap-0.5 text-caption-sm-medium text-danger-primary">
            <Icon icon={WarningTriangleOutline} size="sm" />
            {t("pz-dashboards:workload.over")}
          </span>
        )}
      </span>
      <span aria-hidden className="relative block h-1.5 w-full">
        {limit !== null && (
          <span className="absolute inset-y-0 start-0 rounded-e-xs bg-layer-3" style={{ width: width(limit) }} />
        )}
        <span
          className="absolute inset-y-0 start-0 rounded-e-xs"
          style={{ width: width(value), backgroundColor: cell.over ? "var(--bg-danger-primary)" : BRAND }}
        />
      </span>
    </button>
  );
}
