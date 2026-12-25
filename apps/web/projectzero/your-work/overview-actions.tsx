// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { WidgetOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useHome } from "@/hooks/store/use-home";
import { useDay } from "./use-day";

/** Which day it is, and Plane's button for the widgets at the side of the overview. */
export const OverviewActions = observer(function OverviewActions({ isOnPhone = false }: { isOnPhone?: boolean }) {
  const { t, currentLocale } = useTranslation();
  const { toggleWidgetSettings } = useHome();
  const day = useDay();
  const label = t("home.manage_widgets");
  const icon = <Icon icon={WidgetOutline} />;
  const open = () => toggleWidgetSettings(true);

  if (isOnPhone) return <IconButton variant="secondary" size="md" icon={icon} aria-label={label} onClick={open} />;
  return (
    <div className="flex items-center gap-4">
      <span className="text-body-xs-regular text-tertiary">
        {new Intl.DateTimeFormat(currentLocale, {
          weekday: "long",
          day: "numeric",
          month: "long",
          numberingSystem: "latn",
        }).format(new Date(`${day}T00:00`))}
      </span>
      <Button variant="secondary" size="md" stretch="auto" icon={icon} label={label} onClick={open} />
    </div>
  );
});
