// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { Collapsible } from "@makeplane/propel/components/collapsible";
import {
  WORKSPACE_SIDEBAR_DYNAMIC_NAVIGATION_ITEMS_LINKS,
  WORKSPACE_SIDEBAR_STATIC_PINNED_NAVIGATION_ITEMS_LINKS,
} from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { SidebarItemBase } from "@/components/workspace/sidebar/sidebar-item";
import useLocalStorage from "@/hooks/use-local-storage";
import { useWorkspaceNavigationPreferences } from "@/hooks/use-navigation-preferences";

/** The pages across all projects, closed at first: the list of projects, then Plane's others in the person's own order. */
export const MoreSection = observer(function MoreSection() {
  const { t } = useTranslation();
  const { preferences } = useWorkspaceNavigationPreferences();
  const { storedValue: isOpen, setValue: setIsOpen } = useLocalStorage("od_more_menu_open", false);

  return (
    <Collapsible
      placement="sidebar"
      open={!!isOpen}
      onOpenChange={setIsOpen}
      trigger={<span className="text-body-xs-semibold whitespace-nowrap text-tertiary">{t("sidebar.more")}</span>}
    >
      <div className="flex w-full flex-col gap-px">
        {[
          ...WORKSPACE_SIDEBAR_STATIC_PINNED_NAVIGATION_ITEMS_LINKS,
          ...sortBy(
            WORKSPACE_SIDEBAR_DYNAMIC_NAVIGATION_ITEMS_LINKS,
            ({ key }) => preferences.items[key]?.sort_order ?? 0
          ),
        ].map((item) => (
          // Plane hides what is not pinned. Here there is no second pane to look for it.
          <SidebarItemBase key={item.key} item={item} additionalStaticItems={[item.key]} />
        ))}
      </div>
    </Collapsible>
  );
});
