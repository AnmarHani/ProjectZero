// SPDX-License-Identifier: AGPL-3.0-only

import { HierarchyOutline, WorkItemsOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import type { TRequestDetail } from "../types";
import { ProjectZeroRequestActions } from "./actions";

/** The header of a request's page: where it belongs, and what can be done with it. */
export function ProjectZeroRequestHeader({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const { department, number } = request.pz;
  return (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={department.label}
                icon={<HierarchyOutline className="size-4 text-tertiary" aria-hidden="true" />}
              />
            }
          />
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("pz-requests:requests")}
                icon={<WorkItemsOutline className="size-4 text-tertiary" aria-hidden="true" />}
              />
            }
          />
          <Breadcrumbs.Item component={<BreadcrumbLink label={number} />} />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        <ProjectZeroRequestActions request={request} />
      </Header.RightItem>
    </Header>
  );
}
