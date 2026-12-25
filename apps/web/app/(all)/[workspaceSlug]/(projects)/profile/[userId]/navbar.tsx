/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
// plane imports
import { useTranslation } from "@plane/i18n";
import { Header, EHeaderVariant } from "@plane/blocks/layout";
import { Tabs, TabsList, Tab } from "@makeplane/propel/components/tabs";
// PROJECTZERO-PATCH(W18) begin
import { MoreTabs } from "@/projectzero/your-work/more-tabs";
import { useProfileTabs } from "@/projectzero/your-work/use-profile-tabs";
import { WaitingCount } from "@/projectzero/your-work/waiting-count";
// PROJECTZERO-PATCH(W18) end

type Props = {
  isAuthorized: boolean;
};

export function ProfileNavbar(props: Props) {
  const { isAuthorized } = props;
  const { t } = useTranslation();
  const { workspaceSlug, userId } = useParams();
  const pathname = usePathname();

  const tabsList = useProfileTabs(userId?.toString(), isAuthorized); // PROJECTZERO-PATCH(W18)
  const activeTab = tabsList.find((tab) => pathname === `/${workspaceSlug}/profile/${userId}${tab.selected}`)?.key;
  // PROJECTZERO-PATCH(W18) begin
  const shownTabs = tabsList.filter((tab) => !tab.isInMore || tab.key === activeTab);
  const moreTabs = tabsList.filter((tab) => !shownTabs.includes(tab));
  // PROJECTZERO-PATCH(W18) end

  return (
    <Header variant={EHeaderVariant.SECONDARY} showOnMobile={false} setHeight={false} className="h-12 shrink-0">
      {/* PROJECTZERO-PATCH(W18): the tabs are as wide as they need, so that "More" follows them */}
      <div className="flex h-full min-w-0 flex-1 items-end *:w-auto *:min-w-0">
        <Tabs variant="underline" value={activeTab ?? null}>
          <TabsList aria-label={t("profile.page_label")}>
            {/* PROJECTZERO-PATCH(W18) */}
            {shownTabs.map((tab) => (
              <Tab
                key={tab.key}
                value={tab.key}
                // PROJECTZERO-PATCH(W18) begin: the count stands behind the name, and a tab takes only an icon before it.
                icon={
                  <>
                    {t(tab.i18n_label)}
                    <WaitingCount count={tab.count} />
                  </>
                }
                label=""
                // PROJECTZERO-PATCH(W18) end
                nativeButton={false}
                render={
                  <Link
                    href={`/${workspaceSlug}/profile/${userId}/${tab.route}`}
                    aria-current={activeTab === tab.key ? "page" : undefined}
                  />
                }
              />
            ))}
          </TabsList>
        </Tabs>
        {/* PROJECTZERO-PATCH(W18) begin */}
        {moreTabs.length > 0 && (
          <div className="h-full shrink-0 pt-2">
            <MoreTabs
              tabs={moreTabs.map(({ key, route, i18n_label }) => ({
                key,
                label: t(i18n_label),
                href: `/${workspaceSlug}/profile/${userId}/${route}/`,
              }))}
            />
          </div>
        )}
        {/* PROJECTZERO-PATCH(W18) end */}
      </div>
    </Header>
  );
}
