// SPDX-License-Identifier: AGPL-3.0-only

import { GroupOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { OwnTeams } from "@/projectzero/teams/own-teams";
import type { Route } from "./+types/page";

/** "Teams" in the profile menu. */
export default function TeamsPage({ params: { workspaceSlug } }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <>
      <PageHead title={t("pz-teams:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("pz-teams:title")}
                      icon={<GroupOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                />
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <div className="vertical-scrollbar scrollbar-md h-full w-full overflow-y-auto">
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-6 py-8">
          <p className="text-body-sm-regular text-secondary">{t("pz-teams:about")}</p>
          <OwnTeams workspaceSlug={workspaceSlug} />
        </div>
      </div>
    </>
  );
}
