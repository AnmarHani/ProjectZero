// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "react-router";
import { LogoSpinner } from "@/components/common/logo-spinner";
import { useTranslation } from "@plane/i18n";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { ReportsHeader } from "@/projectzero/reports/header";
import { NewReport } from "@/projectzero/reports/new-report";
import { useProjectReports } from "@/projectzero/reports/use-reports";
import type { TReportStart } from "@/projectzero/services/reports.service";

/** "New report" in a project. */
export default function NewReportPage() {
  const { t } = useTranslation();
  const { workspaceSlug = "", projectId = "" } = useParams();
  const { data, error, mutate } = useProjectReports(projectId);

  const body = () => {
    if (error && error.code !== "not_found" && !data)
      return <CouldNotLoad title={t("pz-reports:could_not_load")} retry={mutate} />;
    if (error || (data && !data.can.includes("create"))) return <NotFound />;
    if (!data)
      return (
        <div className="grid size-full place-items-center">
          <LogoSpinner />
        </div>
      );
    return (
      <NewReport
        key={projectId}
        projectId={projectId}
        workspaceSlug={workspaceSlug}
        // Whoever may make a report gets what it starts with.
        start={data as TReportStart}
        can={data.can}
      />
    );
  };

  return (
    <>
      <PageHead title={t("pz-reports:new")} />
      <AppHeader header={<ReportsHeader workspaceSlug={workspaceSlug} projectId={projectId} isNew />} />
      <ContentWrapper className="lg:overflow-hidden">{body()}</ContentWrapper>
    </>
  );
}
