/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Navigate } from "react-router";
// plane imports
import { PROFILE_SETTINGS_TABS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TProfileSettingsTabs } from "@plane/types";
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
import { PageHead } from "@/components/core/page-title";
import { ProfileSettingsContent } from "@/components/settings/profile/content";
import { ProfileSettingsSidebarRoot, ProfileSettingsTabSelect } from "@/components/settings/profile/sidebar";
// hooks
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { BackToApp } from "@/projectzero/components/back-to-app"; // PROJECTZERO-PATCH(W96)
// local imports
import type { Route } from "../+types/layout";

function ProfileSettingsPage(props: Route.ComponentProps) {
  const { profileTabId } = props.params;
  // router
  const router = useAppRouter();
  // store hooks
  const { data: currentUser } = useUser();
  // translation
  const { t } = useTranslation();
  // derived values
  const activeTab = profileTabId as TProfileSettingsTabs;
  const isAValidTab = PROFILE_SETTINGS_TABS.includes(activeTab);
  const changeTab = (tab: TProfileSettingsTabs) => router.push(`/settings/profile/${tab}`);

  // PROJECTZERO-PATCH(W96): an address without a tab showed a spinner for ever
  if (!isAValidTab) return <Navigate to="/settings/profile/general" replace />;
  if (!currentUser)
    return (
      <div className="grid size-full place-items-center px-4">
        <LogoSpinner />
      </div>
    );

  return (
    <>
      <PageHead title={`${t("profile.label")} - ${t("general_settings")}`} />
      {/* PROJECTZERO-PATCH(W11): reserve the sidebar's width only on wide screens. */}
      <div className="flex size-full flex-col md:flex-row">
        {/* PROJECTZERO-PATCH(W96) begin: a way back into the app */}
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-subtle px-page-x py-3 md:hidden">
          <BackToApp />
          <ProfileSettingsTabSelect activeTab={activeTab} updateActiveTab={changeTab} />
        </div>
        <div className="hidden w-[250px] shrink-0 flex-col border-e border-e-subtle bg-surface-1 pt-3 md:flex">
          <div className="px-3">
            <BackToApp />
          </div>
          <ProfileSettingsSidebarRoot activeTab={activeTab} className="flex-1 border-e-0" updateActiveTab={changeTab} />
        </div>
        {/* PROJECTZERO-PATCH(W96) end */}
        <ProfileSettingsContent
          activeTab={activeTab}
          className="mx-auto min-h-0 w-full max-w-225 min-w-0 grow px-page-x py-6 md:w-fit md:py-20"
        />
      </div>
    </>
  );
}

export default observer(ProfileSettingsPage);
