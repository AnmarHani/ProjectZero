// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TRow, TTemplateKind, TVariableType } from "../../services/template.service";

export type Rows = string[][];
export type Cell = { row: number; column: number };
export type Column = {
  key: string;
  label: string;
  type: TVariableType;
  required?: boolean;
  options?: string[];
  labels?: ReadonlyMap<string, string>;
  hidden?: boolean;
};

/** Carry the non-grid project fields with their row through edits, removals, and failed-row retry. */
export const projectDetails: Column = { key: "project:details", label: "", type: "text", hidden: true };

function projectDetailsOf(project: TRow["project"]) {
  if (!project) return "";
  const details = {
    ...(project.description !== undefined && { description: project.description }),
    ...(project.cover_image !== undefined && { cover_image: project.cover_image }),
    ...(project.logo_props && { logo_props: project.logo_props }),
    ...(project.lead === null && { lead: null }),
  };
  // An upload associated with the New Project window can only be claimed by one project.
  return Object.keys(details).length ? JSON.stringify(details) : "";
}
/** The server reads the original value, including exact money text. Mirror only the digits and known labels on screen. */
export function displayCell(column: Column, raw: string) {
  if (["number", "money", "date"].includes(column.type))
    return raw.replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15));
  return column.labels?.get(raw) ?? raw;
}
export const limits: Record<TTemplateKind, number> = { work_item: 100, cycle: 50, project: 20 };
export const blank = (width: number): string[] => Array(width).fill("");
export const nonempty = (row: string[], width = row.length) => row.slice(0, width).some((value) => value.trim() !== "");
export const addRow = (rows: Rows, width: number) => [...rows, blank(width)];
export const removeRows = (rows: Rows, indexes: number[]) => rows.filter((_, index) => !indexes.includes(index));

export function setCell(rows: Rows, at: Cell, value: string): Rows {
  return rows.map((row, index) =>
    index === at.row ? row.map((old, column) => (column === at.column ? value : old)) : row
  );
}
export function paste(rows: Rows, at: Cell, matrix: Rows, limit = 100, visibleWidth = rows[0]?.length ?? 0) {
  const count = Math.max(rows.length, at.row + matrix.length);
  if (count > limit) return { rows, refused: count };
  const width = rows[0]?.length ?? 0;
  const next = rows.slice();
  for (const [delta, cells] of matrix.entries()) {
    const index = at.row + delta;
    const row = next[index]?.slice() ?? blank(width);
    for (let c = 0; c < cells.length && c + at.column < visibleWidth; c++) row[at.column + c] = cells[c];
    next[index] = row;
  }
  return { rows: next, refused: 0 };
}
export function fillDown(rows: Rows, cell: Cell, rowsBelow = rows.length): Rows {
  return rows.map((row, index) => {
    if (index <= cell.row || index > cell.row + rowsBelow) return row;
    const copy = row.slice();
    copy[cell.column] = rows[cell.row][cell.column];
    return copy;
  });
}

/** A projection by stable variable key preserves answers through a reorder and drops retired questions. */
export function remap(rows: Rows, before: Column[], after: Column[]): Rows {
  return rows.map((row) =>
    after.map((column) => row[before.findIndex((old) => old.key === column.key && old.type === column.type)] ?? "")
  );
}

export function cellsOf(columns: Column[], row?: TRow): string[] {
  return columns.map(({ key }) => {
    if (key === "start") return row?.start ?? "";
    if (key === "project.name") return row?.project?.name ?? "";
    if (key === "project.identifier") return row?.project?.identifier ?? "";
    if (key === "project.lead") return row?.project?.lead ?? "";
    if (key === projectDetails.key) return projectDetailsOf(row?.project);
    return String(row?.values[key.slice(4)] ?? "");
  });
}
export function rowOf(columns: Column[], cells: string[]): TRow {
  const row: TRow = { values: {} };
  columns.forEach(({ key }, index) => {
    const text = cells[index];
    if (!text?.trim()) return;
    if (key === "start") row.start = text;
    else if (key === projectDetails.key) row.project = { ...(JSON.parse(text) as TRow["project"]), ...row.project };
    else if (key.startsWith("project.")) row.project = { ...row.project, [key.slice(8)]: text };
    else row.values[key.slice(4)] = text;
  });
  return row;
}
