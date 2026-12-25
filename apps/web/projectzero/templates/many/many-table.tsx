// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Fragment, useId, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { MoreHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { parse } from "./clipboard";
import { displayCell, fillDown, removeRows, paste, setCell } from "./grid";
import type { Rows, Cell, Column } from "./grid";
import type { Check } from "./use-row-checks";

type Props = {
  columns: Column[];
  extraColumns?: Column[];
  rows: Rows;
  onChange: (rows: Rows) => void;
  checks: Record<number, Check>;
  limit: number;
  onFocusRow?: (row: number) => void;
  fixed?: boolean;
  rowNumbers?: number[];
  disabled?: boolean;
};
export function ManyTable({
  columns,
  extraColumns = [],
  rows,
  onChange,
  checks,
  limit,
  onFocusRow,
  fixed,
  rowNumbers,
  disabled,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const id = useId();
  const all = [...extraColumns, ...columns].filter((column) => !column.hidden);
  const table = useRef<HTMLTableElement>(null);
  const [active, setActive] = useState<Cell>({ row: 0, column: 0 });
  const [end, setEnd] = useState<number | null>(null);
  const [refused, setRefused] = useState(0);
  const original = useRef("");
  const editing = useRef(false);
  const focus = (row: number, column: number) => {
    table.current?.querySelector<HTMLInputElement>(`[data-cell="${row}-${column}"]`)?.focus();
  };
  const update = (next: Rows) => {
    setRefused(0);
    setEnd(null);
    onChange(next);
  };
  const fill = (cell: Cell) =>
    update(
      fillDown(rows, cell, cell.row === active.row && end !== null && end > cell.row ? end - cell.row : undefined)
    );
  const keyDown = (event: KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>, cell: Cell) => {
    const { key, currentTarget: input } = event;
    const { row, column } = cell;
    if (event.nativeEvent.isComposing) return;
    if ((event.ctrlKey || event.metaKey) && key.toLowerCase() === "d") {
      event.preventDefault();
      fill(cell);
      return;
    }
    if (key === "Escape") {
      event.preventDefault();
      if (editing.current) update(setCell(rows, cell, original.current));
      editing.current = false;
      setEnd(null);
      input.select();
      return;
    }
    if (key === "Enter") {
      event.preventDefault();
      if (editing.current) {
        editing.current = false;
        original.current = rows[row][column];
        focus(row + 1, column);
      } else {
        editing.current = true;
        original.current = rows[row][column];
        input.setSelectionRange(input.value.length, input.value.length);
      }
      return;
    }
    if (event.shiftKey && (key === "ArrowDown" || key === "ArrowUp") && !editing.current) {
      event.preventDefault();
      setEnd(Math.max(row, Math.min(rows.length - 1, (end ?? row) + (key === "ArrowDown" ? 1 : -1))));
      return;
    }
    if (key === "Tab") {
      const position = row * all.length + column + (event.shiftKey ? -1 : 1);
      if (position >= 0 && position < rows.length * all.length) {
        event.preventDefault();
        focus(Math.floor(position / all.length), position % all.length);
      }
      return;
    }
    if (editing.current) return;
    const next = currentLocale === "ar" ? -1 : 1;
    const movement: Record<string, [number, number]> = {
      ArrowDown: [1, 0],
      ArrowUp: [-1, 0],
      ArrowLeft: [0, -next],
      ArrowRight: [0, next],
    };
    if (movement[key]) {
      event.preventDefault();
      const [r, c] = movement[key];
      focus(row + r, column + c);
    }
  };
  return (
    <>
      {refused > 0 && (
        <p role="alert" className="text-body-sm-regular text-danger-primary">
          {t("pz-templates:many.too_many", { count: refused, limit })}
        </p>
      )}
      {all.map((column, c) =>
        column.options?.length ? (
          <datalist key={column.key} id={id + "-options-" + c}>
            {[...new Set(column.options)].map((text) => (
              <option key={text} value={text} />
            ))}
          </datalist>
        ) : null
      )}
      <div className="min-h-0 overflow-auto rounded-lg border border-subtle">
        <table
          ref={table}
          role="grid"
          aria-label={t("pz-templates:many.action")}
          className="w-full border-separate border-spacing-0 text-start text-body-sm-regular text-primary"
        >
          <thead className="sticky top-0 z-10 bg-layer-1 text-body-xs-medium text-secondary">
            <tr>
              <th scope="col" className="w-16 border-e border-b border-subtle px-2 py-2">
                {t("pz-templates:many.row")}
              </th>
              {all.map((column) => (
                <th
                  scope="col"
                  key={column.key}
                  className="min-w-44 border-e border-b border-subtle px-3 py-2 text-start"
                >
                  <bdi>{column.label}</bdi>
                  {column.required && " *"}
                </th>
              ))}
              {!fixed && (
                <th scope="col" className="min-w-40 border-b border-subtle px-3 py-2 text-start">
                  {t("pz-templates:many.creates")}
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {rows.map((values, row) => {
              const check = checks[row];
              const problems = (check?.problems ?? []).map((problem) => {
                const field = all.find((col) => col.key === problem.at);
                if (problem.code !== "wrong_answer" || !field) return problem;
                if (field.type === "choice" && field.options?.length)
                  return {
                    at: problem.at,
                    code: problem.code,
                    message: t("pz-templates:many.choice", {
                      options: new Intl.ListFormat(currentLocale, { type: "disjunction" }).format(field.options),
                    }),
                  };
                if (field.type === "date" || field.type === "person")
                  return { at: problem.at, code: problem.code, message: t(`pz-templates:many.${field.type}`) };
                if (field.type === "number" || field.type === "money")
                  return { at: problem.at, code: problem.code, message: t("pz-templates:many.number") };
                return problem;
              });
              const n = rowNumbers?.[row] ?? row + 1;
              const dates = [check?.top?.start, check?.top?.due]
                .filter((date): date is string => !!date)
                .map((date) => renderFormattedDate(date));
              return (
                <Fragment key={n}>
                  <tr>
                    <th
                      scope="row"
                      className="font-normal border-e border-b border-subtle px-2 text-center text-secondary tabular-nums"
                    >
                      <div className="flex items-center justify-center gap-1">
                        {n}
                        {!fixed && (
                          <Menu>
                            <MenuTrigger
                              render={
                                <IconButton
                                  variant="ghost"
                                  size="sm"
                                  disabled={disabled}
                                  aria-label={t("pz-templates:many.row_menu", { n })}
                                  icon={<Icon icon={MoreHorizontalOutline} />}
                                />
                              }
                            />
                            <MenuContent>
                              <MenuItem
                                label={t("pz-templates:many.fill", { name: all[active.column]?.label })}
                                disabled={row === rows.length - 1}
                                onClick={() => fill({ row, column: active.column })}
                              />
                              <MenuItem
                                label={t("pz-templates:many.remove")}
                                onClick={() => {
                                  update(removeRows(rows, [row]));
                                  setActive({ row: 0, column: 0 });
                                  onFocusRow?.(0);
                                }}
                              />
                            </MenuContent>
                          </Menu>
                        )}
                      </div>
                    </th>
                    {all.map((col, column) => {
                      const cell = { row, column };
                      const selected = active.column === column && row >= active.row && row <= (end ?? active.row);
                      const issue = problems.findIndex((problem) => problem.at === col.key);
                      const text = values[column] ?? "";
                      const direction =
                        ("person" === col.type && text.includes("@")) || col.key === "project.identifier"
                          ? "ltr"
                          : "auto";
                      const properties = {
                        disabled,
                        "data-cell": row + "-" + column,
                        "aria-label": t("pz-templates:many.cell", { n, name: col.label }),
                        "aria-invalid": issue >= 0,
                        "aria-describedby": issue >= 0 ? id + "-" + row + "-" + issue : undefined,
                        value: displayCell(col, text),
                        dir: direction,
                        className: "block h-10 w-full resize-none bg-transparent px-3 py-2 outline-none",
                        onFocus: (e: React.FocusEvent<HTMLInputElement | HTMLTextAreaElement>) => {
                          setActive(cell);
                          setEnd(null);
                          onFocusRow?.(row);
                          original.current = text;
                          editing.current = false;
                          e.currentTarget.select();
                        },
                        onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
                          editing.current = true;
                          update(setCell(rows, cell, e.target.value));
                        },
                        onKeyDown: (e: KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>) => keyDown(e, cell),
                        onPaste: (e: React.ClipboardEvent<HTMLInputElement | HTMLTextAreaElement>) => {
                          const pasted = e.clipboardData.getData("text/plain");
                          if (!pasted) return;
                          e.preventDefault();
                          const result = paste(rows, cell, parse(pasted), fixed ? rows.length : limit, all.length);
                          if (result.refused) setRefused(result.refused);
                          else {
                            editing.current = true;
                            update(result.rows);
                          }
                        },
                      };
                      return (
                        <td
                          key={col.key}
                          className={`focus-within:ring-accent-primary relative border-e border-b border-subtle p-0 focus-within:z-1 focus-within:ring-2 focus-within:ring-inset ${issue >= 0 ? "ring-danger-primary ring-1 ring-inset" : ""} ${selected ? "bg-accent-subtle" : ""}`}
                        >
                          {col.type === "long_text" ? (
                            <textarea {...properties} />
                          ) : (
                            <input {...properties} list={col.options?.length ? id + "-options-" + column : undefined} />
                          )}
                          {issue >= 0 && (
                            <span
                              className="pointer-events-none absolute end-1 top-2 font-bold text-danger-primary"
                              aria-hidden="true"
                            >
                              !
                            </span>
                          )}
                          {active.row === row && active.column === column && row < rows.length - 1 && (
                            <button
                              type="button"
                              disabled={disabled}
                              aria-label={t("pz-templates:many.fill", { name: col.label })}
                              title={t("pz-templates:many.fill", { name: col.label })}
                              className="absolute end-0 bottom-0 flex size-4 cursor-crosshair items-end justify-end"
                              onMouseDown={(e) => e.preventDefault()}
                              onClick={() => fill(cell)}
                            >
                              <span className="size-2 rounded-xs bg-accent-primary" />
                            </button>
                          )}
                        </td>
                      );
                    })}
                    {!fixed && (
                      <td className="border-b border-subtle px-3 text-caption-md-regular whitespace-nowrap text-secondary">
                        {check?.ok ? [check.counts?.items, ...dates].join(" · ") : "-"}
                      </td>
                    )}
                  </tr>
                  {problems.length > 0 && (
                    <tr>
                      <td
                        colSpan={all.length + (fixed ? 1 : 2)}
                        className="border-b border-subtle px-3 py-2 text-body-xs-regular text-danger-primary"
                      >
                        {problems.map((problem, i) => (
                          <p
                            id={id + "-" + row + "-" + i}
                            key={problem.at + "-" + problem.code + "-" + problem.message}
                          >
                            {problem.message}
                          </p>
                        ))}
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
