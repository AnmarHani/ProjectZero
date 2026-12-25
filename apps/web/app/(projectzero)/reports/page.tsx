// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { AddOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { ReportsHeader } from "@/projectzero/reports/header";
import { ReportsList } from "@/projectzero/reports/reports-list";
import { useAccess } from "@/projectzero/store/use-access";

/** "Reports" in a project. */
export default function ProjectReportsPage() {
  const { t } = useTranslation();
  const { workspaceSlug = "", projectId = "" } = useParams();
  const { can } = useAccess();
  return (
    <>
      <PageHead title={t("pz-reports:title")} />
      <AppHeader
        header={
          <ReportsHeader workspaceSlug={workspaceSlug} projectId={projectId}>
            {can("project.reports.create", { project: projectId }) && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                icon={<AddOutline />}
                label={t("pz-reports:new")}
                nativeButton={false}
                render={<Link href={`/${workspaceSlug}/projects/${projectId}/reports/new`} />}
              />
            )}
          </ReportsHeader>
        }
      />
      <ContentWrapper>
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-page-x py-6">
          <p className="text-body-sm-regular text-secondary">{t("pz-reports:about")}</p>
          <ReportsList projectId={projectId} workspaceSlug={workspaceSlug} />
        </div>
      </ContentWrapper>
    </>
  );
}
