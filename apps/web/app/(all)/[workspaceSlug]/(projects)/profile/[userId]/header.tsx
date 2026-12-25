/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// ui
import { observer } from "mobx-react";
import { useParams, useRouter } from "next/navigation";
import { ChevronDownOutline, RightSidePaneOutline, YourWorkOutline } from "@makeplane/propel/icons";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { IUserProfileProjectSegregation } from "@plane/types";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { cn } from "@plane/utils";
// components
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { ProfileIssuesFilter } from "@/components/profile/profile-issues-filter";
// hooks
import { useAppTheme } from "@/hooks/store/use-app-theme";
import { useUser, useUserPermissions } from "@/hooks/store/user";
// PROJECTZERO-PATCH(W18) begin
import { PersonalTaskViewControls } from "@/projectzero/components/personal-tasks/view-controls";
import { RequestDisplayMenu } from "@/projectzero/components/requests/list/display-menu";
import { ResolveDisplayMenu } from "@/projectzero/components/requests/resolve/display-menu";
import { DraftButton } from "@/projectzero/your-work/draft-button";
import { OverviewActions } from "@/projectzero/your-work/overview-actions";
import {
  DRAFTS,
  OVERVIEW,
  PERSONAL_TASKS,
  REQUEST_TABS,
  useProfileTabs,
} from "@/projectzero/your-work/use-profile-tabs";
import { WaitingCount } from "@/projectzero/your-work/waiting-count";
// PROJECTZERO-PATCH(W18) end

type TUserProfileHeader = {
  userProjectsData: IUserProfileProjectSegregation | undefined;
  type?: string | undefined;
  showProfileIssuesFilter?: boolean;
};

export const UserProfileHeader = observer(function UserProfileHeader(props: TUserProfileHeader) {
  const { userProjectsData, type = undefined, showProfileIssuesFilter } = props;
  // router
  const { workspaceSlug, userId } = useParams();
  const router = useRouter();
  // store hooks
  const { toggleProfileSidebar, profileSidebarCollapsed } = useAppTheme();
  const { data: currentUser } = useUser();
  const { workspaceUserInfo, allowPermissions } = useUserPermissions();
  const { t } = useTranslation();
  // derived values
  const isAuthorized = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.WORKSPACE
  );

  const tabsList = useProfileTabs(userId?.toString(), isAuthorized); // PROJECTZERO-PATCH(W18)

  if (!workspaceUserInfo) return null;

  const userName = `${userProjectsData?.user_data?.first_name} ${userProjectsData?.user_data?.last_name}`;

  const isCurrentUser = currentUser?.id === userId;

  const breadcrumbLabel = isCurrentUser ? t("profile.page_label") : `${userName} ${t("profile.work")}`;

  return (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={breadcrumbLabel}
                disableTooltip
                icon={<YourWorkOutline className="h-4 w-4 text-tertiary" />}
              />
            }
          />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        {/* PROJECTZERO-PATCH(W18) begin */}
        <div className="hidden md:flex md:items-center">
          {showProfileIssuesFilter && <ProfileIssuesFilter />}
          {type === PERSONAL_TASKS.i18n_label && <PersonalTaskViewControls />}
          {type === REQUEST_TABS.requests.i18n_label && <RequestDisplayMenu />}
          {type === REQUEST_TABS["to-resolve"].i18n_label && <ResolveDisplayMenu />}
          {type === OVERVIEW.i18n_label && <OverviewActions />}
          {type === DRAFTS.i18n_label && <DraftButton />}
        </div>
        {/* PROJECTZERO-PATCH(W18) end */}
        <div className="flex items-center gap-2 md:hidden">
          {/* PROJECTZERO-PATCH(W18) */}
          {type === OVERVIEW.i18n_label && <OverviewActions isOnPhone />}
          <Menu>
            <MenuTrigger
              render={
                <button
                  type="button"
                  className="flex grow items-center justify-center gap-2 rounded-md border border-subtle px-2 py-1.5 text-body-xs-regular text-secondary"
                />
              }
            >
              <span className="flex grow justify-center text-body-xs-regular text-secondary">
                {type ? t(type) : null}
              </span>
              <ChevronDownOutline className="h-4 w-4 text-placeholder" />
            </MenuTrigger>
            <MenuContent side="bottom" align="start">
              {tabsList.map((tab) => (
                <MenuItem
                  key={tab.route}
                  label={t(tab.i18n_label)}
                  trailing={<WaitingCount count={tab.count} />} // PROJECTZERO-PATCH(W18)
                  onClick={() => router.push(`/${workspaceSlug}/profile/${userId}/${tab.route}`)}
                />
              ))}
            </MenuContent>
          </Menu>
          {/* PROJECTZERO-PATCH(W18): one's own page has no card to open */}
          <div className={cn("shrink-0 md:hidden", { hidden: isCurrentUser })}>
            <IconButton
              variant="ghost"
              size="md"
              aria-label={t(
                profileSidebarCollapsed
                  ? "aria_labels.projects_sidebar.expand_sidebar"
                  : "aria_labels.projects_sidebar.collapse_sidebar"
              )}
              onClick={() => {
                toggleProfileSidebar();
              }}
              icon={
                <Icon
                  icon={
                    <RightSidePaneOutline
                      className={cn("size-4", !profileSidebarCollapsed ? "text-accent-primary" : "text-secondary")}
                    />
                  }
                />
              }
            />
          </div>
        </div>
      </Header.RightItem>
    </Header>
  );
});
