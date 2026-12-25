// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useState, type RefObject } from "react";
import { useTranslation } from "@plane/i18n";
import { DAY } from "./model";

export const HEADER = 56;
type Props = {
  container: RefObject<HTMLDivElement | null>;
  scale: number;
  first: number;
  width: number;
  today: number;
};

export function tickDays(scale: number) {
  if (scale >= 32) return 1;
  if (scale >= 16) return 2;
  if (scale >= 5) return 7;
  return 7 * Math.ceil(76 / (7 * scale));
}

// Render only the visible ticks. A long plan must not allocate a cell per calendar day.
export function Axis({ container, scale, first, width, today }: Props) {
  const { currentLocale } = useTranslation();
  const [x, setX] = useState(0);
  useEffect(() => {
    const scroll = container.current;
    if (!scroll) return;
    const update = () => setX(scroll.scrollLeft);
    update();
    scroll.addEventListener("scroll", update);
    return () => scroll.removeEventListener("scroll", update);
  }, [container, scale, first, width]);
  const step = tickDays(scale);
  const left = first + x / scale;
  const initial = Math.floor(left / step) * step;
  const count = Math.ceil(width / (scale * step)) + 2;
  const month = new Intl.DateTimeFormat(currentLocale, {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
    calendar: "gregory",
    numberingSystem: "latn",
  });
  const fmt = new Intl.DateTimeFormat(currentLocale, {
    timeZone: "UTC",
    calendar: "gregory",
    numberingSystem: "latn",
    ...(step > 7
      ? { month: "short", year: "2-digit", day: step < 31 ? "numeric" : undefined }
      : {
          day: "numeric",
          month: step === 7 && scale >= 10 ? "short" : undefined,
          weekday: scale >= 72 ? "short" : undefined,
        }),
  });
  const a = month.format(left * DAY);
  const b = month.format((left + width / scale) * DAY);
  return (
    <div
      className="sticky top-0 z-[8] border-b border-subtle bg-surface-1 text-body-xs-medium tabular-nums"
      style={{ height: HEADER }}
    >
      <div
        className="absolute top-0 flex h-7 items-center truncate px-3 text-primary"
        style={{ insetInlineStart: x, width }}
      >
        <bdi>{a}</bdi>
        {a !== b && (
          <>
            <span className="mx-1 text-tertiary">–</span>
            <bdi>{b}</bdi>
          </>
        )}
      </div>
      {Array.from({ length: count }, (_, i) => {
        const day = initial + step * i;
        const active = day === today;
        return (
          <span
            key={day}
            className={`absolute bottom-0 flex h-7 items-center justify-center overflow-hidden border-s border-subtle whitespace-nowrap ${active ? "bg-accent-primary/10 text-accent-primary" : "text-secondary"}`}
            style={{ insetInlineStart: (day - first) * scale, width: scale * step }}
          >
            <bdi>{fmt.format(day * DAY)}</bdi>
          </span>
        );
      })}
    </div>
  );
}
