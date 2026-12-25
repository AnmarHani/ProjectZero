// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPayload } from "@/projectzero/services/template.service";
import type { TItem } from "./draft";

type Link = { from: number; to: number; type: string; lag_days?: number };
type Schedule =
  | { error: "days" | "missing" | "no_due" | "conflict" | "loop" }
  | { doc: TPayload; start: string; due: string; removed: number | null };

const firstDay = 'ONWORKDAY(START, "next")';
const afterDue = (n: number) => "{{#" + n + ".due}} + 1 working day";
const fromStart = (n: number, days: number) =>
  "{{#" + n + ".start}}" + (days === 1 ? "" : " + " + (days - 1) + (days === 2 ? " working day" : " working days"));

/** Only a matching rule and zero-lag blocker belong to the shortcut. Other dependencies remain independent. */
export function scheduledAfter(item: TItem, links: unknown[] = []): number | null {
  const link = (links as Link[]).find(
    (row) => row.to === item.n && row.type === "FS" && !row.lag_days && item.start === afterDue(row.from)
  );
  return link?.from ?? null;
}

export function scheduledDays(item: TItem): number | null {
  const extra = item.due?.match(/ \+ (\d+) working days?$/)?.[1] ?? "0";
  const days = Number(extra) + 1;
  return item.due === fromStart(item.n, days) ? days : null;
}

/** The new constraint points from the predecessor to the current item. Walk upstream from the predecessor. */
function closesLoop(doc: TPayload, n: number, predecessor: number, links: Link[]) {
  const blockers = new Map<number, number[]>();
  for (const link of links) {
    if (link.type !== "relates_to") blockers.set(link.to, [...(blockers.get(link.to) ?? []), link.from]);
  }
  const pending = [predecessor];
  const visited = new Set<number>();
  while (pending.length) {
    const id = pending.pop()!;
    if (id === n) return true;
    if (visited.has(id)) continue;
    visited.add(id);
    pending.push(...(blockers.get(id) ?? []));
  }

  // A hand-written rule can depend on this item even when no relation exists. Follow the exact date references.
  const dates = new Map<string, string>();
  for (const item of (doc.items ?? []) as TItem[]) {
    dates.set("#" + item.n + ".start", item.start ?? "");
    dates.set("#" + item.n + ".due", item.due ?? "");
  }
  for (const cycle of doc.cycles ?? []) {
    dates.set("cycle" + cycle.n + ".start", cycle.start ?? "");
    dates.set("cycle" + cycle.n + ".end", cycle.end ?? "");
  }
  const reads = ["#" + predecessor + ".due"];
  while (reads.length) {
    const key = reads.pop()!;
    if (key === "#" + n + ".due" || key === "#" + n + ".start") return true;
    const rule = dates.get(key);
    if (!rule) continue;
    dates.delete(key);
    for (const match of rule.matchAll(/\{\{\s*((?:#|cycle)\d+\.(?:start|due|end))\s*\}\}/g)) reads.push(match[1]);
  }
  return false;
}

/** Build a proposal only. The template editor applies both date rules and the blocker in one draft change. */
export function scheduleItem(doc: TPayload, n: number, predecessor: number | null, duration: string): Schedule {
  const normalized = duration.trim().replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) % 16));
  const days = Number(normalized);
  if (!/^\d+$/.test(normalized) || days < 1 || days > 100_000) return { error: "days" };
  const items = (doc.items ?? []) as TItem[];
  const item = items.find((row) => row.n === n);
  if (!item) return { error: "missing" };
  const current = scheduledAfter(item, doc.links);
  const removed = current === predecessor ? null : current;
  const links = ((doc.links ?? []) as Link[]).filter(
    (link) => !(link.from === removed && link.to === n && link.type === "FS" && !link.lag_days)
  );
  if (predecessor !== null) {
    const previous = items.find((row) => row.n === predecessor);
    if (!previous) return { error: "missing" };
    if (closesLoop(doc, n, predecessor, links)) return { error: "loop" };
    if (!previous.due?.trim()) return { error: "no_due" };
    const link = links.find((row) => row.from === predecessor && row.to === n);
    if (link && (link.type !== "FS" || link.lag_days)) return { error: "conflict" };
    if (links.some((row) => row.from === n && row.to === predecessor && row.type === "relates_to"))
      return { error: "conflict" };
    if (!link) links.push({ from: predecessor, to: n, type: "FS", lag_days: 0 });
  }
  const start = predecessor === null ? firstDay : afterDue(predecessor);
  const due = fromStart(n, days);
  const changed = { ...item, start, due };
  const next = items.map((row) => (row.n === n ? changed : row));
  return { doc: { ...doc, items: next, links }, start, due, removed };
}
