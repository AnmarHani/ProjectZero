// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { TooltipPopup } from "@makeplane/propel/elements/tooltip";
import { PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import type { TIssuePriorities, TStateGroups } from "@plane/types";
import { largest } from "../series";
import type { TPoint, TSeries } from "../series";

/** A row that opens what is behind it. Every list of a widget uses it. */
export const ROW =
  "rounded-sm text-start text-body-xs-regular text-primary outline-none enabled:cursor-pointer enabled:hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset";

/** How wide the element is, for charts that show more or fewer names with it. */
export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

export const Swatch = ({ color }: { color: string }) => (
  <span aria-hidden className="size-2.5 shrink-0 rounded-xs" style={{ backgroundColor: color }} />
);

/** What stands before a group's name: its icon where the app has one, so that no colour has to be told apart. */
export function GroupMark({ groupedBy, point, color }: { groupedBy?: string; point: TPoint; color: string }) {
  if (!point.isOther && groupedBy === "priority")
    return <PriorityIcon priority={point.key as TIssuePriorities} className="size-3.5 shrink-0" />;
  if (!point.isOther && groupedBy === "state__group")
    return <StateGroupIcon stateGroup={point.key as TStateGroups} className="shrink-0" />;
  return <Swatch color={color} />;
}

/** What each colour means. A single series needs none: the title names it. */
export function Legend({ items }: { items: { key: string; label: string; color: string; isDashed?: boolean }[] }) {
  return (
    <ul className="flex shrink-0 flex-wrap gap-x-4 gap-y-0.5 text-caption-md-regular text-secondary">
      {items.map(({ key, label, color, isDashed }) => (
        <li key={key} className="flex min-w-0 items-center gap-1.5">
          {isDashed ? (
            <span aria-hidden className="w-3.5 shrink-0 border-t-2 border-dashed" style={{ borderColor: color }} />
          ) : (
            <Swatch color={color} />
          )}
          <span className="truncate">{label}</span>
        </li>
      ))}
    </ul>
  );
}

/** The values of one group, beside the pointer or the focus. */
export function ValuesPopup({ point, series }: { point: TPoint; series: TSeries }) {
  const { t, currentLocale } = useTranslation();
  const lines = [
    ...series.series.map(({ key, label, color }) => ({
      key: key as string,
      label: series.hasBefore ? t("pz-dashboards:comparison.current") : label,
      color: series.series.length === 1 ? (point.color ?? color) : color,
      text: point.text[key],
    })),
    ...(series.hasBefore
      ? [{ key: "before", label: t("pz-dashboards:comparison.previous"), color: "", text: point.text.before }]
      : []),
    ...(series.combined
      ? [{ key: "combined", label: series.combined.label, color: "", text: point.text.combined }]
      : []),
  ];
  return (
    <TooltipPopup
      layout="stacked"
      render={<div dir={currentLocale === "ar" ? "rtl" : "ltr"} className="flex w-52 flex-col" />}
    >
      <p className="w-full shrink-0 border-b border-subtle pb-1.5 text-caption-sm-medium text-primary">{point.name}</p>
      {lines.map(({ key, label, color, text }) => (
        <div key={key} className="flex w-full items-center gap-2 text-caption-sm-regular">
          {color ? <Swatch color={color} /> : <span className="w-2.5 border-t-2 border-dashed border-strong" />}
          <span className="min-w-0 truncate text-tertiary">{label}</span>
          <span className="ms-auto shrink-0 text-caption-sm-medium text-primary">{text}</span>
        </div>
      ))}
    </TooltipPopup>
  );
}

/** A chart with the sentence that a screen reader hears before its values. Its table is one menu entry away. */
export function ChartFigure({
  kind,
  series,
  children,
}: {
  kind: "bar" | "line" | "pie";
  series: TSeries;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const top = largest(series.points);
  return (
    <figure className="flex size-full min-h-0 flex-col gap-1.5">
      <figcaption className="sr-only">
        {t(`pz-dashboards:card.summary.${kind}`, {
          count: series.rows.length,
          label: top?.name ?? "",
          value: top?.text.m0 ?? "",
        })}
      </figcaption>
      {children}
      {series.more > 0 && (
        <p className="shrink-0 text-caption-md-regular text-tertiary">
          {t("pz-dashboards:card.more", { count: series.more })}
        </p>
      )}
    </figure>
  );
}
