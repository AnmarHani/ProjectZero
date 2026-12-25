// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { AlertOctagonOutline, CheckDoneOutline, HelpOutline, WarningTriangleOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { THealth } from "@/projectzero/services/projects-overview.service";
import type { THealthKey } from "./query";

const LOOK = {
  on_track: { icon: CheckDoneOutline, color: "text-success-primary" },
  at_risk: { icon: WarningTriangleOutline, color: "text-warning-primary" },
  late: { icon: AlertOctagonOutline, color: "text-danger-primary" },
  none: { icon: HelpOutline, color: "text-tertiary" },
};

/** Told by a picture and a word, never by the colour alone. */
export function HealthMark({ health, className }: { health: THealthKey; className?: string }) {
  const { t } = useTranslation();
  const { icon, color } = LOOK[health];
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-body-sm-medium whitespace-nowrap", color, className)}>
      <Icon icon={icon} />
      {t(`pz-projects-overview:health.${health}`)}
    </span>
  );
}

/** A day without its hour, such as "15 Mar 2027". */
export const dayText = (day: string, locale: string) =>
  new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
    numberingSystem: "latn",
  }).format(new Date(day));

/** Why the dates and the budget suggest what they do. */
export function useReasons() {
  const { t, currentLocale } = useTranslation();
  return ({ reasons }: THealth) =>
    reasons
      .map(({ code, count, date }) =>
        t(`pz-projects-overview:why.${code}`, { count: count ?? 0, date: date ? dayText(date, currentLocale) : "" })
      )
      .join(" ");
}
