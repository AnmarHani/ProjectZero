// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { FileOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { CommonProjectBreadcrumbs } from "@/components/breadcrumbs/common";
import { useProjectCrumbProps } from "@/components/breadcrumbs/use-project-crumb-props";
import { useProject } from "@/hooks/store/use-project";

type Props = { workspaceSlug: string; projectId: string; isNew?: boolean; children?: ReactNode };

/** The way back to the project and its reports, with the action of the page. */
export const ReportsHeader = observer(function ReportsHeader({ workspaceSlug, projectId, isNew, children }: Props) {
  const { t } = useTranslation();
  const { loader } = useProject();
  const crumb = useProjectCrumbProps(workspaceSlug, projectId);
  return (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs isLoading={loader === "init-loader"}>
          <CommonProjectBreadcrumbs workspaceSlug={workspaceSlug} projectId={projectId} {...crumb} />
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("pz-reports:title")}
                href={`/${workspaceSlug}/projects/${projectId}/reports`}
                icon={<FileOutline className="size-4 text-tertiary" />}
                isLast={!isNew}
              />
            }
            isLast={!isNew}
          />
          {isNew && <Breadcrumbs.Item component={<BreadcrumbLink label={t("pz-reports:new")} isLast />} isLast />}
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>{children}</Header.RightItem>
    </Header>
  );
});
