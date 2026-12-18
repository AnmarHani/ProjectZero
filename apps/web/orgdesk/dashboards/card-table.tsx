// SPDX-License-Identifier: AGPL-3.0-only

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@makeplane/propel/components/table";
import { useTranslation } from "@plane/i18n";
import type { TMeasureKey, TPoint, TSeries } from "./series";

type TColumn = { key: TMeasureKey | "combined" | "empty"; label: string };

/**
 * Every group of a card with each measure, the combined value and how many items had no value. It is the table kind,
 * and the text that stands in for every chart.
 */
export function OrgdeskCardTable({ series, onPick }: { series: TSeries; onPick?: (point: TPoint) => void }) {
  const { t } = useTranslation();
  const columns: TColumn[] = [
    ...series.series.map(({ key, label }) => ({ key, label })),
    ...(series.combined ? [{ key: "combined" as const, label: series.combined.label }] : []),
    ...(series.hasEmpty ? [{ key: "empty" as const, label: t("od-dashboards:card.without_value") }] : []),
  ];
  const row = (point: TPoint, isTotal = false) => (
    <TableRow key={isTotal ? "total" : point.key} interactive={!isTotal && !!onPick}>
      <TableCell pinned="none" padding="cell">
        {!isTotal && onPick ? (
          <button type="button" className="text-start hover:underline" onClick={() => onPick(point)}>
            {point.name}
          </button>
        ) : (
          <span className={isTotal ? "text-body-xs-medium text-primary" : undefined}>{point.name}</span>
        )}
      </TableCell>
      {columns.map(({ key }) => (
        <TableCell key={key} pinned="none" padding="cell" align="end">
          <span className={isTotal ? "text-body-xs-medium text-primary" : undefined}>{point.text[key]}</span>
        </TableCell>
      ))}
    </TableRow>
  );
  return (
    <Table variant="plain">
      <TableHeader>
        <TableRow>
          <TableHead label={t("od-dashboards:card.group")} pinned="none" />
          {columns.map(({ key, label }) => (
            <TableHead key={key} label={label} pinned="none" align="end" />
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {series.rows.map((point) => row(point))}
        {row(series.total, true)}
      </TableBody>
    </Table>
  );
}
