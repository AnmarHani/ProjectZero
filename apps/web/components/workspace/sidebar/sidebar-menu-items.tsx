/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { useMemo } from "react";
import { observer } from "mobx-react";
// plane imports
import { WORKSPACE_SIDEBAR_STATIC_NAVIGATION_ITEMS } from "@plane/constants";
import { usePersonalNavigationPreferences } from "@/hooks/use-navigation-preferences";
// ORGDESK-PATCH(W18) begin
import { NotificationAppSidebarOption } from "@/components/workspace-notifications/notification-app-sidebar-option";
import { DASHBOARDS_ENTRY } from "@/orgdesk/dashboards/sidebar-entry"; // ORGDESK-PATCH(WS4)
import { useWorkTabs } from "@/orgdesk/your-work/use-work-tabs";
import { WaitingCount } from "@/orgdesk/your-work/waiting-count";
// ORGDESK-PATCH(W18) end
import { SidebarItemBase } from "./sidebar-item";

// ORGDESK-PATCH(W5): a person's own pages only. Those of the section "Workspace" are in our "More"
export const SidebarMenuItems = observer(function SidebarMenuItems() {
  // hooks
  const { preferences: personalPreferences } = usePersonalNavigationPreferences();
  // ORGDESK-PATCH(W18) begin
  const { sidebarCount } = useWorkTabs();
  const renderCount = (key: string, workspaceSlug: string) =>
    key === "inbox" ? (
      <NotificationAppSidebarOption workspaceSlug={workspaceSlug} />
    ) : (
      key === "your_work" && <WaitingCount count={sidebarCount} />
    );
  // ORGDESK-PATCH(W18) end

  // Filter static navigation items based on personal preferences
  const filteredStaticNavigationItems = useMemo(() => {
    // ORGDESK-PATCH(W18) begin: Home and Drafts are part of "Your work", which starts the list
    const { "your-work": yourWork, inbox, stickies } = WORKSPACE_SIDEBAR_STATIC_NAVIGATION_ITEMS;
    // ORGDESK-PATCH(WS4): Dashboards in the place of Analytics
    return [yourWork, inbox, ...(personalPreferences.items.stickies?.enabled ? [stickies] : []), DASHBOARDS_ENTRY];
    // ORGDESK-PATCH(W18) end
  }, [personalPreferences]);

  return (
    <>
      <div className="flex w-full flex-col gap-px">
        {/* ORGDESK-PATCH(W18) begin */}
        {filteredStaticNavigationItems.map((item) => (
          <SidebarItemBase
            key={item.key}
            item={item}
            additionalRender={renderCount}
            additionalStaticItems={["inbox", DASHBOARDS_ENTRY.key]} // ORGDESK-PATCH(WS4)
          />
        ))}
        {/* ORGDESK-PATCH(W18) end */}
      </div>
    </>
  );
});
