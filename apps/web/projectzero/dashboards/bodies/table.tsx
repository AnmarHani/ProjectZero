// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { textsOf } from "../series";
import type { TMeasureKey, TPoint, TSeries } from "../series";
import { GroupMark, ROW } from "./parts";

type TColumn = { key: TMeasureKey | "combined" | "empty"; label: string };

type Props = {
  series: TSeries;
  groupedBy?: string;
  onPick?: (point?: TPoint, options?: { empty?: boolean }) => void;
};

const HEAD = "sticky top-0 z-10 bg-surface-1 px-1.5 pb-1 font-regular";
const CELL = "border-t border-subtle p-0";

/**
 * Every group with each measure, the combined value and how many had no value. None is cut. It is the table kind, and
 * the text that stands in for every chart.
 */
export function TableBody({ series, groupedBy, onPick }: Props) {
  const { t, currentLocale } = useTranslation();
  const names: Record<string, string> = textsOf(currentLocale).editor.keys;
  const columns: TColumn[] = [
    ...series.series.map(({ key, label }) => ({ key, label })),
    ...(series.combined ? [{ key: "combined" as const, label: series.combined.label }] : []),
    ...(series.hasEmpty ? [{ key: "empty" as const, label: t("pz-dashboards:card.without_value") }] : []),
  ];
  const hasMarks = series.rows.some(({ color }) => color);
  const row = (point: TPoint, isTotal = false) => {
    const target = isTotal ? undefined : point;
    const text = cn(ROW, "flex min-h-7.5 w-full items-center gap-1.5 px-1.5", isTotal && "font-semibold");
    return (
      <tr key={isTotal ? "total" : point.key}>
        <th scope="row" className={CELL}>
          <button type="button" disabled={!onPick} className={text} onClick={() => onPick?.(target)}>
            {hasMarks && !isTotal && (
              <GroupMark groupedBy={groupedBy} point={point} color={point.color ?? "transparent"} />
            )}
            <bdi className="min-w-0 leading-tight [overflow-wrap:anywhere]">{point.name}</bdi>
          </button>
        </th>
        {columns.map(({ key }) => {
          const isEmpty = key === "empty";
          return (
            <td key={key} className={CELL}>
              <button
                type="button"
                disabled={!onPick || (isEmpty && point.text.empty === "0")}
                className={cn(text, "justify-end whitespace-nowrap tabular-nums", isEmpty && "text-tertiary")}
                onClick={() => onPick?.(target, isEmpty ? { empty: true } : undefined)}
              >
                {point.text[key]}
              </button>
            </td>
          );
        })}
      </tr>
    );
  };
  return (
    <div className="vertical-scrollbar -mx-1.5 h-full overflow-auto">
      <table className="w-full border-separate border-spacing-0">
        <thead className="text-caption-md-regular text-tertiary">
          <tr>
            <th scope="col" className={cn(HEAD, "text-start")}>
              {names[groupedBy ?? ""] ?? t("pz-dashboards:card.group")}
            </th>
            {columns.map(({ key, label }) => (
              <th key={key} scope="col" className={cn(HEAD, "text-end")}>
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {series.rows.map((point) => row(point))}
          {row(series.total, true)}
        </tbody>
      </table>
    </div>
  );
}
