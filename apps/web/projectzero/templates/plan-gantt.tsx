// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useState } from "react";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import type { TPlan } from "@/projectzero/services/template.service";
import { ganttRows } from "./gantt";

const rowHeight = 52;
const center = (index: number) => index * rowHeight + rowHeight / 2;

export function PlanGantt({ plan, expanded = false }: { plan: TPlan; expanded?: boolean }) {
  const { t, currentLocale } = useTranslation();
  const [selected, setSelected] = useState("");
  const [open, setOpen] = useState(expanded);
  const arrow = useId();
  const active = plan.modules.find((m) => String(m.n) === selected);
  const fmt = new Intl.DateTimeFormat(currentLocale, {
    timeZone: "UTC",
    day: "numeric",
    month: "short",
    year: "2-digit",
  });
  const date = (s: string) => fmt.format(new Date(s + "T00:00:00Z"));
  const { bars, connectors, ticks, width } = ganttRows(plan.items, plan.links ?? [], active?.n ?? null, plan.cycles);
  const height = bars.length * rowHeight;
  const title = t("pz-templates:gantt.title");
  return (
    <details
      open={open}
      className="min-w-0 rounded-lg border border-subtle bg-surface-1"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="cursor-pointer px-3 py-2 text-body-sm-medium text-primary">{title}</summary>
      {open && (
        <>
          {plan.modules.length > 0 && (
            <div className="px-3 pb-2">
              <SelectField
                size="md"
                width="fit"
                aria-label={t("pz-templates:gantt.module")}
                value={active ? selected : ""}
                onValueChange={(val) => setSelected(val ?? "")}
                options={[
                  { value: "", label: t("pz-templates:gantt.all") },
                  ...plan.modules.map((m) => ({ value: String(m.n), label: m.name })),
                ]}
              />
            </div>
          )}
          {ticks.length === 0 ? (
            <p className="px-3 pb-3 text-body-xs-regular text-secondary">
              {t(bars.length ? "pz-templates:gantt.no_dates" : "pz-templates:gantt.empty")}
            </p>
          ) : (
            <div
              dir="ltr"
              role="region"
              aria-label={title}
              tabIndex={0}
              className="max-h-96 max-w-full overflow-auto border-t border-subtle"
            >
              <div className="flex w-max">
                <div className="sticky start-0 z-10 w-40 shrink-0 border-e border-subtle bg-surface-1" dir="ltr">
                  <div
                    className="sticky top-0 h-8 bg-layer-1 px-2 py-2 text-body-xs-medium text-secondary"
                    dir={currentLocale === "ar" ? "rtl" : "ltr"}
                  >
                    {t("pz-templates:gantt.dates")}
                  </div>
                  {bars.map(({ item, links, isCycle }) => {
                    const blockers = links.filter((l) => l.type === "FS").map((l) => "#" + l.from);
                    const span =
                      item.start && item.due
                        ? t("pz-templates:gantt.range", { start: date(item.start), due: date(item.due) })
                        : item.start
                          ? t("pz-templates:gantt.begins", { date: date(item.start) })
                          : item.due
                            ? t("pz-templates:gantt.ends", { date: date(item.due) })
                            : t("pz-templates:gantt.undated");
                    const after = blockers.length ? t("pz-templates:gantt.after", { tasks: blockers.join(", ") }) : "";
                    return (
                      <div
                        key={(isCycle ? "cycle" : "item") + item.n}
                        className="flex flex-col justify-center border-t border-subtle px-2"
                        dir={currentLocale === "ar" ? "rtl" : "ltr"}
                        style={{ height: rowHeight }}
                        title={[item.title, span, after].join(" ")}
                      >
                        <div className="flex items-center gap-1 text-body-xs-medium text-primary">
                          <span className="shrink-0 text-tertiary" dir="auto">
                            {isCycle ? t("pz-templates:kind.cycle") : "#" + item.n}
                          </span>
                          <bdi className="truncate">{item.title}</bdi>
                        </div>
                        <span className="truncate text-caption-md-regular text-secondary">{span}</span>
                        {after && <span className="truncate text-caption-md-medium text-accent-primary">{after}</span>}
                      </div>
                    );
                  })}
                </div>
                <div aria-hidden="true" style={{ width }}>
                  <div className="sticky top-0 z-1 h-8 bg-layer-1 text-body-xs-medium text-secondary">
                    {ticks.map((tick) => (
                      <span
                        key={tick.time}
                        className="absolute top-2 whitespace-nowrap"
                        style={{ insetInlineStart: tick.x }}
                      >
                        {fmt.format(tick.time)}
                      </span>
                    ))}
                  </div>
                  <svg width={width} height={height} className="text-accent-primary">
                    <defs>
                      <marker id={arrow} markerWidth="5" markerHeight="5" refX="4" refY="2.5" orient="auto">
                        <path d="M0 0 L5 2.5 L0 5 Z" fill="currentColor" />
                      </marker>
                    </defs>
                    {ticks.map((tick) => (
                      <line key={tick.time} x1={tick.x} x2={tick.x} y2={height} stroke="currentColor" opacity=".15" />
                    ))}
                    {bars.map(({ item, bar, isCycle }, index) => (
                      <g key={(isCycle ? "cycle" : "item") + item.n}>
                        <line
                          y1={index * rowHeight}
                          y2={index * rowHeight}
                          x2={width}
                          stroke="currentColor"
                          opacity=".1"
                        />
                        {isCycle && bar && (
                          <rect
                            x={bar.left}
                            y="0"
                            width={Math.max(3, bar.right - bar.left)}
                            height={height}
                            fill="currentColor"
                            opacity=".07"
                          />
                        )}
                        {bar && (
                          <rect
                            x={bar.left}
                            y={center(index) - (isCycle ? 10 : 7)}
                            width={Math.max(3, bar.right - bar.left)}
                            height={isCycle ? 20 : 14}
                            rx="4"
                            fill="currentColor"
                            opacity={item.start && item.due ? 0.85 : 0.4}
                          />
                        )}
                      </g>
                    ))}
                    {connectors.map(({ from, to, start, end }) => {
                      const direction = from < to ? 1 : -1;
                      return (
                        <path
                          key={`${from}-${to}-${start}-${end}`}
                          d={`M${start},${center(from)} v${direction * 16} H${end} V${center(to) - direction * 9}`}
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          markerEnd={`url(#${arrow})`}
                        />
                      );
                    })}
                  </svg>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </details>
  );
}
