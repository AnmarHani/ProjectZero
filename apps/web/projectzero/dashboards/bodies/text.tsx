// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { textParts, widgetTotal } from "../text-variables";
import type { TWidgetReference } from "../text-variables";
import type { TDashboard, TFilterTree } from "../types";
import { useCardData } from "../use-card-data";
import { DocumentLink } from "./document";

type Props = {
  dashboard: TDashboard;
  cardId: string;
  text: string;
  visitFilters?: TFilterTree;
};

const WidgetValue = observer(function WidgetValue({ dashboardId, card, visitFilters, savedFilters }: TWidgetReference) {
  const { currentLocale } = useTranslation();
  const { data, error } = useCardData(dashboardId, card, visitFilters, true, savedFilters, false);
  return <bdi>{widgetTotal(error ? undefined : data, currentLocale)}</bdi>;
});

export const TextBody = observer(function TextBody({ dashboard, cardId, text, visitFilters }: Props) {
  const { currentLocale } = useTranslation();
  const { data: user } = useUser();
  const [today, setToday] = useState(() => new Date());
  const hasDate = text.includes("{{today}}");
  useEffect(() => {
    if (!hasDate) return;
    setToday(new Date());
    const clock = window.setInterval(() => setToday(new Date()), 60_000);
    return () => window.clearInterval(clock);
  }, [hasDate]);

  const parts = textParts(text, {
    dashboard,
    cardId,
    visitFilters,
    viewer: user?.display_name,
    today,
    timeZone: user?.user_timezone || undefined,
    locale: currentLocale,
  });
  const occurrences = new Map<string, number>();
  return (
    <p
      dir="auto"
      className="size-full overflow-y-auto text-body-sm-regular break-words whitespace-pre-wrap text-secondary"
    >
      {parts.map((part) => {
        if (typeof part === "string") return part;
        const name = "value" in part ? part.value : "pageId" in part ? part.pageId : part.card.id;
        const occurrence = (occurrences.get(name) ?? 0) + 1;
        occurrences.set(name, occurrence);
        const key = `${name}-${occurrence}`;
        if ("value" in part) return <bdi key={key}>{part.value}</bdi>;
        if ("pageId" in part) return <DocumentLink key={key} {...part} />;
        return <WidgetValue key={key} {...part} />;
      })}
    </p>
  );
});
