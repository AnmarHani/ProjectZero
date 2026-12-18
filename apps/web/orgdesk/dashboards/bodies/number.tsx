// SPDX-License-Identifier: AGPL-3.0-only

import type { TSeries } from "../series";

/** The figure with its unit. With two measures and nothing to combine them, both figures with their names. */
export function NumberBody({ series, onPick }: { series: TSeries; onPick?: () => void }) {
  const figures = series.combined
    ? [{ key: "combined", label: series.combined.label, text: series.total.text.combined }]
    : series.series.map(({ key, label }) => ({ key, label, text: series.total.text[key] }));
  const isNamed = figures.length > 1 || !!series.combined;
  return (
    <div className="flex size-full flex-wrap content-center items-center gap-x-8 gap-y-2">
      {figures.map(({ key, label, text }) => (
        <div key={key} className="flex min-w-0 flex-col gap-1">
          {onPick ? (
            <button type="button" className="text-start text-h3-semibold text-primary hover:underline" onClick={onPick}>
              {text}
            </button>
          ) : (
            <span className="text-h3-semibold text-primary">{text}</span>
          )}
          {isNamed && <span className="truncate text-body-xs-regular text-tertiary">{label}</span>}
        </div>
      ))}
    </div>
  );
}
