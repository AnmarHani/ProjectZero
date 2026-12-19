// SPDX-License-Identifier: AGPL-3.0-only

import { memo, useEffect, useMemo, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { BarOutline, MoreHorizontalOutline, TableOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { OrgdeskMoveItems, useCanArrange } from "./grid/move-menu";
import { OrgdeskWidgetHeader } from "./grid/widget-header";
import { BarBody } from "./bodies/bar";
import { LineBody } from "./bodies/line";
import { NumberBody } from "./bodies/number";
import { PieBody } from "./bodies/pie";
import { ProgressBody } from "./bodies/progress";
import { TableBody } from "./bodies/table";
import { TextBody } from "./bodies/text";
import { CARD_CLICK, CARD_MENU } from "./extensions";
import { toSeries } from "./series";
import type { TPoint, TSeries } from "./series";
import { useCardData } from "./use-card-data";
import type { TCard, TCardResult, TDashboard, TFilterTree } from "./types";

const CHARTS = new Set(["bar", "line", "pie"]);

type Props = {
  dashboard: TDashboard;
  card: TCard;
  visitFilters?: TFilterTree;
  /** Told every answer, so that the page can say when the numbers are from and whether some were left out. */
  onResult?: (cardId: string, result: TCardResult | undefined) => void;
};

/** In place of the numbers: why there are none, and a way to ask again when that can help. */
function CardMessage({ text, retry }: { text: string; retry?: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="flex size-full flex-col items-center justify-center gap-2 text-center">
      <p className="text-body-xs-regular text-tertiary">{text}</p>
      {retry && <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={retry} />}
    </div>
  );
}

/** One widget of a dashboard. It asks for its own numbers and draws them with Plane's charts. */
export const OrgdeskDashboardCard = memo(function OrgdeskDashboardCard(props: Props) {
  const { dashboard, card, visitFilters, onResult } = props;
  const { t, currentLocale } = useTranslation();
  const { data: result, error, isValidating, mutate } = useCardData(dashboard.id, card, visitFilters);
  const [asTable, setAsTable] = useState(false);
  const canArrange = useCanArrange();
  const series = useMemo(
    () => (result && !result.error ? toSeries(result, currentLocale) : undefined),
    [result, currentLocale]
  );

  useEffect(() => {
    onResult?.(card.id, result);
  }, [card.id, result, onResult]);

  const title = card.title || t(`od-dashboards:card.kind.${card.kind}`);
  const hasNumbers = !!series && !!result && result.total.count > 0;
  const canSwap = CHARTS.has(card.kind) && hasNumbers;
  const pick = CARD_CLICK.length
    ? (point?: TPoint, options?: { empty?: boolean }) => {
        if (point?.isOther && canSwap) {
          setAsTable(true);
          return;
        }
        CARD_CLICK.some((handle) => handle({ dashboard, card, result, visitFilters, point, empty: options?.empty }));
      }
    : undefined;

  const drawn = (shown: TSeries) => {
    if (asTable && canSwap) return <TableBody series={shown} onPick={pick} />;
    switch (card.kind) {
      case "number":
        return <NumberBody series={shown} onPick={pick && (() => pick())} />;
      case "bar":
        return <BarBody series={shown} onPick={pick} />;
      case "line":
        return <LineBody series={shown} onPick={pick} />;
      case "pie":
        return <PieBody series={shown} onPick={pick} />;
      case "progress":
        return <ProgressBody series={shown} spec={card.spec} title={title} onPick={pick && (() => pick())} />;
      default:
        return <TableBody series={shown} onPick={pick} />;
    }
  };

  const body = () => {
    if (card.kind === "text") return <TextBody text={card.spec.text ?? ""} />;
    if (!result) {
      if (error) return <CardMessage text={t("od-dashboards:card.could_not_load")} retry={() => void mutate()} />;
      return (
        <Loader className="size-full">
          <Loader.Item height="100%" width="100%" />
        </Loader>
      );
    }
    if (result.error) return <CardMessage text={result.error.message} />;
    if (!series || result.total.count === 0) return <CardMessage text={t("od-dashboards:card.nothing")} />;
    return drawn(series);
  };

  const menuProps = { dashboard, card, result, visitFilters };
  const visibleMenuItems = CARD_MENU.filter(({ show }) => !show || show(menuProps));
  const hasMenu = canSwap || canArrange || visibleMenuItems.length > 0;
  return (
    <section
      aria-label={title}
      aria-busy={isValidating}
      className="flex h-full flex-col overflow-hidden rounded-lg border-sm border-subtle bg-surface-1"
    >
      <OrgdeskWidgetHeader title={title}>
        {hasMenu && (
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("od-dashboards:card.menu", { name: title })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              {canSwap && (
                <MenuItem
                  icon={<Icon icon={asTable ? BarOutline : TableOutline} />}
                  label={t(asTable ? "od-dashboards:card.as_chart" : "od-dashboards:card.as_table")}
                  onClick={() => setAsTable((before) => !before)}
                />
              )}
              {visibleMenuItems.map(({ key, Item }) => (
                <Item key={key} {...menuProps} />
              ))}
              <OrgdeskMoveItems />
            </MenuContent>
          </Menu>
        )}
      </OrgdeskWidgetHeader>
      {/* On a new answer the last picture stays, paler, until it arrives. */}
      <div className={cn("min-h-0 flex-1 px-3 pb-3 transition-opacity", isValidating && result && "opacity-50")}>
        {body()}
      </div>
      {!!result?.ignored.length && (
        <p className="shrink-0 px-3 pb-2 text-body-xs-regular text-tertiary">{t("od-dashboards:card.ignored")}</p>
      )}
    </section>
  );
});
