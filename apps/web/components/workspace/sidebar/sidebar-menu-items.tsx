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
// PROJECTZERO-PATCH(W18) begin
import { NotificationAppSidebarOption } from "@/components/workspace-notifications/notification-app-sidebar-option";
import { MEETINGS_ENTRY } from "@/projectzero/calendar/sidebar-entry"; // PROJECTZERO-PATCH(WM492)
import { AUTOMATIONS_ENTRY, useManagesRules } from "@/projectzero/automations/navigation"; // PROJECTZERO-PATCH(W44)
import { DASHBOARDS_ENTRY } from "@/projectzero/dashboards/sidebar-entry"; // PROJECTZERO-PATCH(WS4)
import { VIEWS_ENTRY } from "@/projectzero/components/views/links"; // PROJECTZERO-PATCH(W41)
import { DOCS_ENTRY } from "@/projectzero/docs/sidebar-entry"; // PROJECTZERO-PATCH(WD482)
import { FORMS_ENTRY } from "@/projectzero/forms/sidebar-entry"; // PROJECTZERO-PATCH(W77)
import { useWorkTabs } from "@/projectzero/your-work/use-work-tabs";
import { WaitingCount } from "@/projectzero/your-work/waiting-count";
// PROJECTZERO-PATCH(W18) end
import { SidebarItemBase } from "./sidebar-item";

// PROJECTZERO-PATCH(W5): a person's own pages only. Those of the section "Workspace" are in our "More"
export const SidebarMenuItems = observer(function SidebarMenuItems() {
  // hooks
  const { preferences: personalPreferences } = usePersonalNavigationPreferences();
  // PROJECTZERO-PATCH(W18) begin
  const managesRules = useManagesRules(); // PROJECTZERO-PATCH(W44)
  const { sidebarCount } = useWorkTabs();
  const renderCount = (key: string, workspaceSlug: string) =>
    key === "inbox" ? (
      <NotificationAppSidebarOption workspaceSlug={workspaceSlug} />
    ) : (
      key === "your_work" && <WaitingCount count={sidebarCount} />
    );
  // PROJECTZERO-PATCH(W18) end

  // Filter static navigation items based on personal preferences
  const filteredStaticNavigationItems = useMemo(() => {
    // PROJECTZERO-PATCH(W18) begin: Home and Drafts are part of "Your work", which starts the list
    const { "your-work": yourWork, inbox, stickies } = WORKSPACE_SIDEBAR_STATIC_NAVIGATION_ITEMS;
    // PROJECTZERO-PATCH(WS4): Dashboards in the place of Analytics
    return [
      yourWork,
      inbox,
      MEETINGS_ENTRY, // PROJECTZERO-PATCH(WM492)
      ...(personalPreferences.items.stickies?.enabled ? [stickies] : []),
      DASHBOARDS_ENTRY,
      VIEWS_ENTRY, // PROJECTZERO-PATCH(W41)
      DOCS_ENTRY,
      FORMS_ENTRY, // PROJECTZERO-PATCH(W77)
      ...(managesRules ? [AUTOMATIONS_ENTRY] : []), // PROJECTZERO-PATCH(W44)
    ]; // PROJECTZERO-PATCH(WD482)
    // PROJECTZERO-PATCH(W18) end
  }, [personalPreferences, managesRules]); // PROJECTZERO-PATCH(W44)

  return (
    <>
      <div className="flex w-full flex-col gap-px">
        {/* PROJECTZERO-PATCH(W18) begin */}
        {filteredStaticNavigationItems.map((item) => (
          <SidebarItemBase
            key={item.key}
            item={item}
            additionalRender={renderCount}
            additionalStaticItems={[
              "inbox",
              MEETINGS_ENTRY.key,
              DASHBOARDS_ENTRY.key,
              DOCS_ENTRY.key,
              FORMS_ENTRY.key,
              VIEWS_ENTRY.key,
              AUTOMATIONS_ENTRY.key,
            ]} // PROJECTZERO-PATCH(W44) PROJECTZERO-PATCH(WS4) PROJECTZERO-PATCH(WD482) PROJECTZERO-PATCH(WM492) PROJECTZERO-PATCH(W77)
          />
        ))}
        {/* PROJECTZERO-PATCH(W18) end */}
      </div>
    </>
  );
});
