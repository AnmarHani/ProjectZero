// SPDX-License-Identifier: AGPL-3.0-only

import { LinearProgress } from "@makeplane/propel/components/linear-progress";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { BRAND } from "../colors";
import { formatShare, formatValue } from "../series";
import type { TSeries } from "../series";
import type { TCardSpec } from "../types";

type Props = {
  series: TSeries;
  spec: TCardSpec;
  title: string;
  /** More than one row high, with room for a ring in place of the bar. */
  isTall: boolean;
  onPick?: () => void;
  share?: number | null;
};

/** "62%" with "31 of 50" and a bar, or a ring where there is room. The target is the second measure or a number. */
export function ProgressBody({ series, spec, title, isTall, onPick, share = series.total.combined }: Props) {
  const { t, currentLocale } = useTranslation();
  const { total } = series;
  const target =
    spec.target === null || spec.target === undefined
      ? total.text.m1
      : formatValue(spec.target, series.series[0]?.unit ?? null, currentLocale);
  const part = Math.max(0, Math.min(1, share ?? 0));
  const percent = formatShare(share, currentLocale);
  const amounts = t("pz-dashboards:card.progress", { value: total.text.m0, target });
  const text = "min-w-0 rounded-sm text-body-xs-regular text-secondary";
  const summary = onPick ? (
    <button
      type="button"
      onClick={onPick}
      className={cn(
        text,
        "outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong",
        !isTall && "truncate"
      )}
    >
      {amounts}
    </button>
  ) : (
    <p className={cn(text, !isTall && "truncate")}>{amounts}</p>
  );

  if (isTall)
    return (
      <div className="flex size-full flex-col items-center justify-center gap-2">
        <div
          role="progressbar"
          aria-label={title}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(part * 100)}
          className="relative aspect-square max-h-48 min-h-0 flex-1"
        >
          <svg aria-hidden viewBox="0 0 100 100" className="size-full -rotate-90">
            <circle cx={50} cy={50} r={42} fill="none" stroke="var(--bg-layer-3)" strokeWidth={11} />
            {part > 0 && (
              <circle
                cx={50}
                cy={50}
                r={42}
                fill="none"
                stroke={BRAND}
                strokeWidth={11}
                strokeLinecap="round"
                pathLength={100}
                strokeDasharray={`${part * 100} 100`}
              />
            )}
          </svg>
          <span className="absolute inset-0 grid place-items-center text-h3-semibold text-primary tabular-nums">
            {percent}
          </span>
        </div>
        {summary}
      </div>
    );
  return (
    <div className="flex size-full flex-col justify-center gap-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-h5-semibold text-primary tabular-nums">{percent}</span>
        {summary}
      </div>
      <LinearProgress aria-label={title} size="md" variant="brand" showValue={false} value={part * 100} />
    </div>
  );
}
