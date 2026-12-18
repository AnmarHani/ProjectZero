// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { Collapsible } from "@makeplane/propel/components/collapsible";
import {
  WORKSPACE_SIDEBAR_DYNAMIC_NAVIGATION_ITEMS_LINKS,
  WORKSPACE_SIDEBAR_STATIC_PINNED_NAVIGATION_ITEMS_LINKS,
} from "@plane/constants";
import type { IWorkspaceSidebarNavigationItem } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";
import { useTranslation } from "@plane/i18n";
import { SidebarItemBase } from "@/components/workspace/sidebar/sidebar-item";
import useLocalStorage from "@/hooks/use-local-storage";
import { useWorkspaceNavigationPreferences } from "@/hooks/use-navigation-preferences";
import { useAccess } from "@/orgdesk/store/use-access";
import { mayUseTemplates } from "@/orgdesk/templates/may-use";

/** Our page of templates, after the list of projects (FR-24.5). Who sees it is decided by our permissions. */
export const TEMPLATES_ITEM: IWorkspaceSidebarNavigationItem = {
  key: "od_templates",
  labelTranslationKey: "od-templates:title",
  href: "/templates/",
  access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER, EUserWorkspaceRoles.GUEST],
  highlight: (pathname: string, url: string) => pathname.startsWith(url),
};

/** Analytics is opened from the ready-made dashboards. */
const ELSEWHERE = new Set(["analytics"]);

/** The pages across all projects, closed at first: the list of projects, then Plane's others in the person's own order. */
export const MoreSection = observer(function MoreSection() {
  const { t } = useTranslation();
  const { preferences } = useWorkspaceNavigationPreferences();
  const { me } = useAccess();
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
          ...(mayUseTemplates(me) ? [TEMPLATES_ITEM] : []),
          ...sortBy(
            WORKSPACE_SIDEBAR_DYNAMIC_NAVIGATION_ITEMS_LINKS.filter(({ key }) => !ELSEWHERE.has(key)),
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
