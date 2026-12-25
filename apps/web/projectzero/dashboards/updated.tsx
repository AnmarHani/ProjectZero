// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { LockOutline, RefreshOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useRefreshCards } from "./use-card-data";

const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86400],
  ["hour", 3600],
  ["minute", 60],
];

const FOCUS = "rounded-md outline-none focus-visible:ring-2 focus-visible:ring-accent-strong";

/** When the numbers are from, counting on by itself. A press asks for them again. */
export function Updated({ dashboardId, time, hasNotice }: { dashboardId: string; time?: string; hasNotice: boolean }) {
  const { t, currentLocale } = useTranslation();
  const refresh = useRefreshCards(dashboardId);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  const seconds = time ? Math.max(0, (now - new Date(time).getTime()) / 1000) : 0;
  const [unit, size] = UNITS.find(([, length]) => seconds >= length) ?? ["second", 1];
  // Western digits in Arabic too, as everywhere in the app.
  const ago = new Intl.RelativeTimeFormat(`${currentLocale}-u-nu-latn`, { numeric: "auto" }).format(
    unit === "second" ? 0 : -Math.floor(seconds / size),
    unit
  );
  return (
    <>
      {hasNotice && (
        <Tooltip label={t("pz-dashboards:page.scope")}>
          <span
            role="img"
            aria-label={t("pz-dashboards:page.scope")}
            // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- lets keyboard users read the note
            tabIndex={0}
            className={`flex size-6 items-center justify-center ${FOCUS}`}
          >
            <Icon icon={LockOutline} size="sm" tint="tertiary" />
          </span>
        </Tooltip>
      )}
      <Tooltip label={t("pz-dashboards:page.refresh")}>
        <button
          type="button"
          onClick={() => void refresh()}
          className={`flex h-7 cursor-pointer items-center gap-1.5 px-1.5 text-body-xs-regular text-tertiary hover:bg-layer-transparent-hover hover:text-secondary ${FOCUS}`}
        >
          {time && <time dateTime={time}>{t("pz-dashboards:page.updated", { time: ago })}</time>}
          <Icon icon={RefreshOutline} size="sm" />
          <span className="sr-only">{t("pz-dashboards:page.refresh")}</span>
        </button>
      </Tooltip>
    </>
  );
}
