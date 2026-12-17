// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { HierarchyOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { NotFound } from "@/orgdesk/components/not-found";
import { useAccess } from "@/orgdesk/store/use-access";
import { managedDepartments } from "./managed";
import type { TDepartment } from "./managed";

type Props = {
  /** The code in the address. */
  code: string;
  /** The parts of the path after the department. */
  path: { label: string; href?: string }[];
  actions?: (department: TDepartment) => ReactNode;
  children: (department: TDepartment) => ReactNode;
};

/** A page below a department. A wrong code and somebody else's department look the same. */
export function DepartmentPage({ code, path, actions, children }: Props) {
  const { me } = useAccess();
  const department = managedDepartments(me).find((one) => one.code === code);
  if (!me) return null;
  if (!department) return <NotFound />;
  return (
    <>
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink
                      label={department.name.label}
                      icon={<HierarchyOutline className="size-4 text-tertiary" />}
                    />
                  }
                />
                {path.map(({ label, href }, index) => (
                  <Breadcrumbs.Item
                    key={label}
                    component={<BreadcrumbLink label={label} href={href} isLast={index === path.length - 1} />}
                  />
                ))}
              </Breadcrumbs>
            </Header.LeftItem>
            {actions && <Header.RightItem>{actions(department)}</Header.RightItem>}
          </Header>
        }
      />
      <ContentWrapper>{children(department)}</ContentWrapper>
    </>
  );
}
