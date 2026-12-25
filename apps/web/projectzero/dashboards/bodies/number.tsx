// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { ArrowDownOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { BRAND } from "../colors";
import { goodOf } from "../good";
import { axisOf, paths } from "../scale";
import { formatValue, NONE } from "../series";
import type { TPoint, TSeries } from "../series";
import type { TCardResult, TCardSpec, TComparison, TPeriod } from "../types";

type TPick = (period?: Pick<TPoint, "key" | "name" | "isOther">) => void;

type Props = {
  series: TSeries;
  spec: TCardSpec;
  result: TCardResult;
  /** More than one row high, with room for the line below the figure. */
  isTall: boolean;
  onPick?: TPick;
};

/** The figure, how it changed since the period before, and a small line of its last periods. */
export function NumberBody({ series, spec, result, isTall, onPick }: Props) {
  const figures = series.combined
    ? [{ key: "combined" as const, unit: series.combined.unit, label: series.combined.label }]
    : series.series;
  const { comparison, trend } = result;
  const line = figures.length === 1 && trend && trend.filter(({ value }) => value !== null).length > 1 && (
    <Sparkline trend={trend} isTall={isTall} />
  );
  return (
    <div className={cn("@container flex size-full", isTall ? "flex-col justify-between gap-3" : "items-center gap-3")}>
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-6 gap-y-1">
        {figures.map(({ key, unit, label }, index) => {
          const text = series.total.text[key];
          const figure = cn("min-w-0 truncate tabular-nums", isTall ? "text-h2-semibold" : "text-h3-semibold");
          return (
            <div key={key} className="flex max-w-full min-w-0 flex-col">
              <div className={cn("flex max-w-full min-w-0 items-center gap-2", isTall && "flex-wrap")}>
                {onPick ? (
                  <button
                    type="button"
                    className={cn(
                      figure,
                      "rounded-sm text-start text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
                    )}
                    title={text}
                    onClick={() => onPick()}
                  >
                    {text}
                  </button>
                ) : (
                  <span className={cn(figure, "text-primary")} title={text}>
                    {text}
                  </span>
                )}
                {comparison && (
                  <Change
                    comparison={comparison}
                    index={index}
                    unit={unit}
                    good={goodOf(spec)}
                    isWhole={!!series.combined}
                    onPick={onPick}
                  />
                )}
              </div>
              {figures.length > 1 && <span className="truncate text-caption-md-regular text-tertiary">{label}</span>}
            </div>
          );
        })}
      </div>
      {line}
    </div>
  );
}

const daysOf = ({ from, to }: TPeriod, locale: string) =>
  new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
    calendar: "gregory",
    numberingSystem: "latn",
  }).formatRange(new Date(from), new Date(to));

function Change({
  comparison,
  index,
  unit,
  good,
  isWhole,
  onPick,
}: {
  comparison: TComparison;
  index: number;
  unit: TCardResult["measures"][number]["unit"];
  good: ReturnType<typeof goodOf>;
  /** The two measures count as one combined value. */
  isWhole: boolean;
  onPick?: TPick;
}) {
  const { t, currentLocale: locale } = useTranslation();
  const change = comparison.changes[index];
  const { total } = comparison.previous;
  const before = formatValue(isWhole ? total.combined : total.values[index], unit, locale);
  const period = daysOf(comparison.previous, locale);
  const direction = Math.sign(Number(change?.absolute ?? 0));
  const amount =
    !change || change.absolute === null
      ? NONE
      : change.relative === null
        ? formatValue(String(change.absolute).replace("-", ""), unit, locale)
        : new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 0, numberingSystem: "latn" }).format(
            Math.abs(Number(change.relative))
          );
  const said = t(
    !change || change.absolute === null
      ? "pz-dashboards:change.unknown"
      : direction > 0
        ? "pz-dashboards:change.more"
        : direction < 0
          ? "pz-dashboards:change.less"
          : "pz-dashboards:change.same",
    { amount, before, period }
  );
  const isGood = direction !== 0 && good !== "neither" ? direction > 0 === (good === "up") : null;
  const look = cn(
    "inline-flex h-5 shrink-0 items-center gap-0.5 rounded-sm px-1 text-caption-md-medium tabular-nums outline-none",
    isGood === null
      ? "bg-layer-3 text-secondary"
      : isGood
        ? "bg-success-subtle text-success-primary"
        : "bg-danger-subtle text-danger-primary"
  );
  const inner = (
    <>
      {direction !== 0 && (
        <span className={cn("flex", direction > 0 && "rotate-180")}>
          <Icon icon={ArrowDownOutline} size="sm" />
        </span>
      )}
      <span aria-hidden>{direction === 0 && change?.absolute !== null ? t("pz-dashboards:change.none") : amount}</span>
      <span className="sr-only">{said}</span>
    </>
  );
  return (
    <Tooltip label={said}>
      {onPick && Number(total.values[index] ?? 0) !== 0 ? (
        <button
          type="button"
          className={cn(look, "cursor-pointer focus-visible:ring-2 focus-visible:ring-accent-strong")}
          onClick={() => onPick({ key: "previous", name: period, isOther: false })}
        >
          {inner}
        </button>
      ) : (
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- lets keyboard users read what it compares
        <span className={cn(look, "focus-visible:ring-2 focus-visible:ring-accent-strong")} tabIndex={0}>
          {inner}
        </span>
      )}
    </Tooltip>
  );
}

/** Where the number comes from. The figure beside it says the rest, so it has no axis and no names. */
function Sparkline({ trend, isTall }: { trend: NonNullable<TCardResult["trend"]>; isTall: boolean }) {
  const { t, currentLocale } = useTranslation();
  const values = trend.map(({ value }) => (value === null ? null : Number(value)));
  const { at } = axisOf(values, false);
  const last = values[values.length - 1];
  return (
    <div
      dir="ltr"
      role="img"
      aria-label={t("pz-dashboards:change.trend", {
        values: trend
          .map(({ value }) => formatValue(value, null, currentLocale))
          .join(currentLocale === "ar" ? "، " : ", "),
      })}
      className={cn(
        "relative shrink-0",
        isTall ? "min-h-0 w-full flex-1" : "hidden h-8 w-[30%] max-w-28 min-w-14 @min-[13rem]:block"
      )}
    >
      <svg
        aria-hidden
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 size-full overflow-visible"
      >
        {paths(values.map((value) => (value === null ? null : at(value)))).map((path) => (
          <g key={path}>
            <path d={`${path}V100H${path.slice(1).split(" ")[0]}Z`} fill={BRAND} fillOpacity={0.1} />
            <path
              d={path}
              fill="none"
              stroke={BRAND}
              strokeWidth={2}
              strokeLinejoin="round"
              strokeLinecap="round"
              vectorEffect="non-scaling-stroke"
            />
          </g>
        ))}
      </svg>
      {last !== null && (
        <span
          aria-hidden
          className="absolute size-2 translate-x-1/2 translate-y-1/2 rounded-full border-2 border-(--bg-surface-1)"
          style={{ bottom: `${at(last) * 100}%`, right: `${50 / values.length}%`, backgroundColor: BRAND }}
        />
      )}
    </div>
  );
}
