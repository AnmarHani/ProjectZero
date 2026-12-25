// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Button } from "@makeplane/propel/components/button";
import { ERowVariant, Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn, renderFormattedDate } from "@plane/utils";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TTaskColumn, TTaskRow } from "../types";
import { NONE } from "../series";

/** What a name and any other column need to be read, in pixels. */
const WIDTHS: Partial<Record<TTaskColumn, string>> = {
  name: "minmax(8rem,2fr)",
  ref: "minmax(4.5rem,0.6fr)",
  due: "minmax(6rem,0.9fr)",
};
const NAME = 170;
const OTHER = 100;
/** Where there is no room for all columns the last of these go first. "See all" still has them. */
const FIRST_KEPT: TTaskColumn[] = ["name", "due", "status", "place", "assignees", "ref"];

function cell(row: TTaskRow, column: TTaskColumn, locale: string) {
  if (column === "assignees") return row.assignees.join(locale === "ar" ? "، " : ", ") || NONE;
  if (column === "due")
    return row.due ? (row.approval_step ? dateAndTime(row.due) : renderFormattedDate(row.due)) : NONE;
  return row[column] || NONE;
}

export function TaskListBody({
  rows,
  columns: chosen,
  width,
  total,
  onAll,
  onOpen,
}: {
  rows: TTaskRow[];
  columns: TTaskColumn[];
  /** Of the widget. It decides how many columns there are. */
  width: number;
  /** How many there are, of which these are the first. */
  total: number;
  onAll?: () => void;
  onOpen?: (item: TTaskRow) => void;
}) {
  const { t, currentLocale } = useTranslation();
  const room = width ? Math.max(2, 1 + Math.floor((width - NAME) / OTHER)) : chosen.length;
  const kept = new Set(FIRST_KEPT.filter((column) => chosen.includes(column)).slice(0, room));
  const columns = chosen.filter((column) => kept.has(column));
  const style = {
    gridTemplateColumns: columns.map((key) => WIDTHS[key] ?? "minmax(5rem,1fr)").join(" "),
  };
  return (
    <div className="flex size-full flex-col">
      <div className="vertical-scrollbar -mx-1.5 min-h-0 flex-1 overflow-auto">
        <div className="min-w-full">
          <div
            className="sticky top-0 z-10 grid gap-3 border-b border-subtle bg-surface-1 px-1.5 pb-1 text-caption-md-regular text-tertiary"
            style={style}
          >
            {columns.map((column) => (
              <span key={column}>{t(`pz-dashboards:widgets.column.${column}`)}</span>
            ))}
          </div>
          {rows.map((row) => (
            <Row
              key={row.id}
              variant={ERowVariant.HUGGING}
              className="border-b border-subtle last:border-b-transparent hover:bg-layer-transparent-hover"
            >
              <button
                type="button"
                disabled={!onOpen}
                onClick={() => onOpen?.(row)}
                style={style}
                className="grid min-h-8 w-full items-center gap-3 rounded-sm px-1.5 text-start text-body-xs-regular text-secondary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset enabled:cursor-pointer"
              >
                {columns.map((column) => {
                  const value = cell(row, column, currentLocale);
                  return (
                    <bdi
                      key={column}
                      title={value}
                      className={cn("truncate", column === "name" && "text-body-xs-medium text-primary")}
                    >
                      {value}
                    </bdi>
                  );
                })}
              </button>
            </Row>
          ))}
        </div>
      </div>
      {onAll && total > rows.length && (
        <div className="-mx-2 flex pt-1">
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-dashboards:widgets.all", { count: total })}
            onClick={onAll}
          />
        </div>
      )}
    </div>
  );
}
