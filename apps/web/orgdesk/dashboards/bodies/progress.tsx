// SPDX-License-Identifier: AGPL-3.0-only

import { LinearProgress } from "@makeplane/propel/components/linear-progress";
import { useTranslation } from "@plane/i18n";
import { formatShare, formatValue } from "../series";
import type { TSeries } from "../series";
import type { TCardSpec } from "../types";

/** Plane's progress bar and "62% · 31 of 50". The target is the second measure, or the number the card was given. */
export function ProgressBody({ series, spec, title }: { series: TSeries; spec: TCardSpec; title: string }) {
  const { t, currentLocale } = useTranslation();
  const { total } = series;
  const share = total.combined;
  const target =
    spec.target === null || spec.target === undefined
      ? total.text.m1
      : formatValue(spec.target, series.series[0]?.unit ?? null, currentLocale);
  return (
    <div className="flex size-full flex-col justify-center gap-2">
      <LinearProgress
        aria-label={title}
        size="md"
        variant="brand"
        showValue={false}
        value={Math.max(0, Math.min(100, (share ?? 0) * 100))}
      />
      <p className="flex flex-wrap items-baseline gap-1.5 text-body-sm-medium text-primary">
        <span>{formatShare(share, currentLocale)}</span>
        <span aria-hidden="true">·</span>
        <span>{t("od-dashboards:card.progress", { value: total.text.m0, target })}</span>
      </p>
    </div>
  );
}
