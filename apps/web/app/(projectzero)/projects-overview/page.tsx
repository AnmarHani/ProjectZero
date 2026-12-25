// SPDX-License-Identifier: AGPL-3.0-only

import { ProjectsOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { ProjectsOverview } from "@/projectzero/projects-overview/overview";
import { ProjectsSwitch } from "@/projectzero/projects-overview/switch";

/** "Overview" beside the cards of all projects. */
export default function ProjectsOverviewPage() {
  const { t } = useTranslation();
  return (
    <>
      <PageHead title={t("pz-projects-overview:title")} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem className="flex-nowrap">
              <Breadcrumbs className="shrink-0 flex-grow-0 max-md:hidden">
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={t("pz-shell:navigation.all_projects")}
                      icon={<ProjectsOutline className="size-4 text-tertiary" />}
                    />
                  }
                />
              </Breadcrumbs>
              <ProjectsSwitch current="overview" />
            </Header.LeftItem>
          </Header>
        }
      />
      <ContentWrapper>
        <div className="flex w-full flex-col gap-6 px-page-x py-6">
          <ProjectsOverview />
        </div>
      </ContentWrapper>
    </>
  );
}
