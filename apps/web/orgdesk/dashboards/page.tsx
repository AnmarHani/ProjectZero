// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { DashboardsOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EHeaderVariant, Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { CreateDashboardDialog } from "./create-dialog";
import { OrgdeskDashboardList } from "./dashboard-list";
import type { TDashboardsTab } from "./dashboard-list";

const TABS: { key: TDashboardsTab; text: string }[] = [
  { key: "mine", text: "od-dashboards:tabs.mine" },
  { key: "shared", text: "od-dashboards:tabs.shared" },
  { key: "ready-made", text: "od-dashboards:tabs.ready_made" },
];

/** The page "Dashboards" in Plane's list page parts: the person's own, those shared with them, and ready-made ones. */
export function OrgdeskDashboardsPage({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const asked = useSearchParams().get("tab");
  const tab = TABS.find(({ key }) => key === asked)?.key ?? "mine";
  const [isCreating, setIsCreating] = useState(false);
  const title = t("od-dashboards:title");

  return (
    <>
      <PageHead title={title} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={title}
                      icon={<DashboardsOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem>
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("od-dashboards:new")}
                onClick={() => setIsCreating(true)}
              />
            </Header.RightItem>
          </Header>
        }
      />
      <div className="flex h-full w-full flex-col overflow-hidden">
        <Header variant={EHeaderVariant.SECONDARY}>
          <Header.LeftItem>
            <Tabs variant="underline" value={tab}>
              <div className="-mb-2">
                <TabsList aria-label={t("od-dashboards:tabs.label")}>
                  {TABS.map(({ key, text }) => (
                    <Tab
                      key={key}
                      value={key}
                      label={t(text)}
                      nativeButton={false}
                      render={<Link href={`/${workspaceSlug}/dashboards/${key === "mine" ? "" : `?tab=${key}`}`} />}
                    />
                  ))}
                </TabsList>
              </div>
            </Tabs>
          </Header.LeftItem>
        </Header>
        <ContentWrapper>
          <OrgdeskDashboardList tab={tab} workspaceSlug={workspaceSlug} onCreate={() => setIsCreating(true)} />
        </ContentWrapper>
      </div>
      {isCreating && <CreateDashboardDialog workspaceSlug={workspaceSlug} onClose={() => setIsCreating(false)} />}
    </>
  );
}
