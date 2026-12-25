// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPlanLink, TPlannedItem, TPlannedCycle } from "../services/template.service";

const DAY = 86_400_000;
const day = (iso: string | null) => (iso ? Date.parse(iso + "T00:00:00Z") / DAY : null);

type Task = Pick<TPlannedItem, "n" | "title" | "modules" | "start" | "due">;

/** Dates are calendar days. Keep undated rows and avoid allocating a cell for every day of a large range. */
export function ganttRows(items: Task[], links: TPlanLink[], moduleId: number | null, cycles: TPlannedCycle[] = []) {
  const tasks = items.filter((item) => moduleId === null || item.modules.includes(moduleId));
  const incoming = new Map<number, TPlanLink[]>();
  for (const link of links) {
    if (link.type === "relates_to") continue;
    const list = incoming.get(link.to) ?? [];
    list.push(link);
    incoming.set(link.to, list);
  }
  let first = Infinity,
    last = -Infinity;
  const cycleRows = cycles.map(({ n, name, start, end }) => ({
    n,
    title: name,
    start,
    due: end,
    modules: [],
  }));
  const rows = [...cycleRows, ...tasks].map((item, index) => {
    const isCycle = index < cycleRows.length;
    const start = day(item.start ?? item.due),
      end = day(item.due ?? item.start);
    const dated = start !== null && end !== null && Number.isFinite(start) && Number.isFinite(end) && end >= start;
    if (dated) {
      first = Math.min(first, start);
      last = Math.max(last, end);
    }
    return { item, isCycle, span: dated ? { start, end } : null, links: isCycle ? [] : (incoming.get(item.n) ?? []) };
  });
  const days = last - first + 1;
  const width = Math.max(300, Math.min(1440, days * 40));
  const x = (date: number) => 12 + ((date - first) * (width - 24)) / days;
  const bars = rows.map(({ span, item, isCycle, links: incomingLinks }) => ({
    item,
    isCycle,
    links: incomingLinks,
    bar: span ? { left: x(span.start), right: x(span.end + 1) } : null,
  }));
  const step = Math.max(1, Math.ceil((90 * days) / (width - 24)));
  const ticks = Array.from({ length: days > 0 ? Math.floor((days - 1) / step) + 1 : 0 }, (_, index) => {
    const d = first + index * step;
    if (x(d) + 85 > width) return null;
    return { time: d * DAY, x: x(d) };
  }).filter((tick) => tick !== null);
  const indexById = new Map(tasks.map((item, i) => [item.n, i + cycles.length]));
  const connectors = bars.flatMap((target, to) =>
    target.links.flatMap((link) => {
      const from = indexById.get(link.from);
      if (from === undefined || from === to || !target.bar) return [];
      const source = bars[from].bar;
      if (!source) return [];
      return [
        {
          from,
          to,
          start: link.type[0] === "F" ? source.right : source.left,
          end: link.type[1] === "S" ? target.bar.left : target.bar.right,
        },
      ];
    })
  );
  return { bars, connectors, ticks, width };
}
