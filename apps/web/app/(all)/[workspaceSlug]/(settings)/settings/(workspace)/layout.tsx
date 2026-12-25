/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { usePathname } from "next/navigation";
import { Outlet } from "react-router";
// components
import { NotAuthorizedView } from "@/components/auth-screens/not-authorized-view";
import { getWorkspaceActivePath, pathnameToAccessKey } from "@/components/settings/helper";
import { SettingsMobileNav } from "@/components/settings/mobile/nav";
// plane imports
import { WORKSPACE_SETTINGS } from "@plane/constants"; // PROJECTZERO-PATCH(W15)
// components
import { WorkspaceSettingsSidebarRoot } from "@/components/settings/workspace/sidebar";
// hooks
import { useUserPermissions } from "@/hooks/store/user";
import { FailingJobsBanner } from "@/projectzero/jobs/failing-banner"; // PROJECTZERO-PATCH(W15)
import { useSettingsPages } from "@/projectzero/settings/pages"; // PROJECTZERO-PATCH(W15)

import type { Route } from "./+types/layout";

const WorkspaceSettingLayout = observer(function WorkspaceSettingLayout({ params }: Route.ComponentProps) {
  // router
  const { workspaceSlug } = params;
  // store hooks
  const { workspaceUserInfo } = useUserPermissions();
  const { canOpen, isLoading } = useSettingsPages(workspaceSlug); // PROJECTZERO-PATCH(W15)
  // next hooks
  const pathname = usePathname();
  // derived values
  const { accessKey } = pathnameToAccessKey(pathname);
  // PROJECTZERO-PATCH(W15) begin
  const page = Object.values(WORKSPACE_SETTINGS).find(({ href }) => href === accessKey);
  const isAuthorized = isLoading || (!!page && canOpen(page));
  // PROJECTZERO-PATCH(W15) end

  return (
    <>
      <SettingsMobileNav
        hamburgerContent={WorkspaceSettingsSidebarRoot}
        activePath={getWorkspaceActivePath(pathname) || ""}
      />
      <FailingJobsBanner /> {/* PROJECTZERO-PATCH(W15) */}
      <div className="inset-y-0 flex min-h-0 w-full flex-1 flex-row">
        {workspaceUserInfo && !isAuthorized ? (
          <NotAuthorizedView section="settings" className="h-auto" />
        ) : (
          <div className="relative flex size-full">
            <div className="hidden h-full md:block">
              <WorkspaceSettingsSidebarRoot />
            </div>
            <Outlet />
          </div>
        )}
      </div>
    </>
  );
});

export default WorkspaceSettingLayout;
