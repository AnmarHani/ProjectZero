// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type {
  TPayload,
  TProjectDraft,
  TTemplateLabel,
  TTemplateState,
  TTemplateView,
} from "../../services/template.service";
import { itemsOf, nextNumber, PRIORITIES } from "../draft";

export const projectTabs = ["items", "cycles", "modules", "states", "labels", "views", "settings"] as const;
export type ProjectTab = (typeof projectTabs)[number];
export const limits = { cycles: 20, modules: 50, states: 30, labels: 100 } as const;
export const groups = ["backlog", "unstarted", "started", "blocked", "completed", "cancelled"] as const;
export const defaultColor = "#64748B";

export function tabForProblem(path: string): ProjectTab | undefined {
  const [part, section] = path.split(".");
  if (part === "cycles" || part === "modules") return part;
  if (part === "project")
    return section === "states" || section === "labels" || section === "views" ? section : "settings";
}

export const editProject = (doc: TPayload, patch: Partial<TProjectDraft>): TPayload => ({
  ...doc,
  project: { ...doc.project, ...patch },
});

export function moveRow<T>(rows: T[], index: number, by: -1 | 1) {
  const next = index + by;
  if (!rows[index] || !rows[next]) return rows;
  const copy = [...rows];
  [copy[index], copy[next]] = [copy[next], copy[index]];
  return copy;
}

export function addPart(doc: TPayload, part: "cycles" | "modules"): TPayload {
  const rows = doc[part] ?? [];
  if (rows.length >= limits[part]) return doc;
  const row = { n: nextNumber(rows), name: "" };
  return {
    ...doc,
    [part]: [...rows, row],
    project: { ...doc.project, features: { ...doc.project?.features, [part]: true } },
  };
}

/** These rows have no persisted IDs. Keep their keys across immutable edits and moves without sending IDs to the server. */
const keys = new WeakMap<object, number>();
let sequence = 0;
export function rowKey(row: object) {
  if (!keys.has(row)) keys.set(row, ++sequence);
  return keys.get(row)!;
}
export function updated<T extends object>(row: T, edit: Partial<T>): T {
  const next = { ...row, ...edit };
  keys.set(next, rowKey(row));
  return next;
}

/** Check membership and external date references once per draft, allowing a cycle to use its own start. */
export function references(doc: TPayload) {
  const cycles = new Set<number>();
  const modules = new Set<number>();
  for (const item of itemsOf(doc)) {
    if (item.cycle != null) cycles.add(item.cycle);
    for (const n of item.modules ?? []) modules.add(n);
  }
  function scan(value: unknown, own?: number) {
    if (typeof value === "string") {
      for (const match of value.matchAll(/\{\{\s*cycle(\d+)\.(?:start|end)\s*\}\}/g)) {
        const n = Number(match[1]);
        if (n !== own) cycles.add(n);
      }
    } else if (value && typeof value === "object") {
      for (const part of Object.values(value)) scan(part, own);
    }
  }
  scan({ ...doc, cycles: undefined });
  for (const row of doc.cycles ?? []) scan(row, row.n);
  return { cycles, modules };
}

export function partsWithout(doc: TPayload, part: "cycles" | "modules", n: number) {
  if (references(doc)[part].has(n)) return doc;
  return { ...doc, [part]: doc[part]?.filter((row) => row.n !== n) };
}

export function changeState(doc: TPayload, index: number, edit: Partial<TTemplateState>): TPayload {
  const states = doc.project?.states ?? [];
  const old = states[index];
  if (!old) return doc;
  const next = updated(old, edit);
  const changed = states.map((row, i) =>
    i === index ? next : edit.default && row.default ? updated(row, { default: false }) : row
  );
  const items = itemsOf(doc).map((item) =>
    item.state?.name === old.name && (edit.name !== undefined || edit.group !== undefined)
      ? Object.assign({}, item, { state: { name: next.name, group: next.group } })
      : item
  );
  return { ...editProject(doc, { states: changed }), items };
}

export function changeLabel(doc: TPayload, index: number, edit: Partial<TTemplateLabel>): TPayload {
  const labels = doc.project?.labels ?? [];
  const old = labels[index];
  if (!old) return doc;
  const next = updated(old, edit);
  const items = itemsOf(doc).map((item) => {
    if (!item.labels?.some((label) => label.name === old.name)) return item;
    const changed = item.labels.map((label) => (label.name === old.name ? Object.assign({}, label, edit) : label));
    return Object.assign({}, item, { labels: changed });
  });
  return { ...editProject(doc, { labels: labels.map((row, i) => (i === index ? next : row)) }), items };
}

export function withoutState(states: TTemplateState[], index: number) {
  const next = states.filter((_, i) => i !== index);
  if (next.length && !next.some((row) => row.default)) next[0] = updated(next[0], { default: true });
  return next;
}

/** Show only the filter values the capture service saved. Display settings are not filters. */
export function viewFilters(view: TTemplateView, t?: (key: string) => string) {
  const chips: string[] = [];
  const collect = (part: unknown, path: string) => {
    if (part == null || part === "") return;
    if (typeof part === "object") {
      if (Array.isArray(part)) for (const value of part) collect(value, path);
      else for (const [key, value] of Object.entries(part)) collect(value, key);
    } else if (t && path === "priority" && PRIORITIES.some((option) => option === part)) {
      chips.push(t("priority") + " · " + t("pz-filters:priority." + part));
    } else if (t && path === "state_group" && groups.some((option) => option === part)) {
      chips.push(t("pz-templates:editor.properties.group") + " · " + t("pz-filters:state_group." + part));
    } else chips.push([path, String(part)].filter(Boolean).join(" · "));
  };
  collect(view.filters, "");
  collect(view.rich_filters, "");
  return [...new Set(chips)];
}
