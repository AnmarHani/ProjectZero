// SPDX-License-Identifier: AGPL-3.0-only

import { HierarchyOutline, WorkItemsOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import type { TRequestDetail } from "../types";
import { OrgdeskRequestActions } from "./actions";

/** The header of a request's page: where it belongs, and what can be done with it. */
export function OrgdeskRequestHeader({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const { department, number } = request.od;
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
                label={t("od-requests:tab.requests")}
                icon={<WorkItemsOutline className="size-4 text-tertiary" aria-hidden="true" />}
              />
            }
          />
          <Breadcrumbs.Item component={<BreadcrumbLink label={number} />} />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        <OrgdeskRequestActions request={request} />
      </Header.RightItem>
    </Header>
  );
}
