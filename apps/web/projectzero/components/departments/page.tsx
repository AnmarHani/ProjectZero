// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { HierarchyOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { NotFound } from "@/projectzero/components/not-found";
import { useAccess } from "@/projectzero/store/use-access";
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

/** The header of a department's pages: its name, then the path below it. */
export function DepartmentHeader({
  label,
  path = [],
  actions,
}: {
  label: string;
  path?: Props["path"];
  actions?: ReactNode;
}) {
  return (
    <AppHeader
      header={
        <Header>
          <Header.LeftItem>
            <Breadcrumbs>
              <Breadcrumbs.Item
                component={
                  <BreadcrumbLink
                    label={label}
                    icon={<HierarchyOutline className="size-4 text-tertiary" />}
                    isLast={path.length === 0}
                  />
                }
              />
              {path.map(({ label: part, href }, index) => (
                <Breadcrumbs.Item
                  key={part}
                  component={<BreadcrumbLink label={part} href={href} isLast={index === path.length - 1} />}
                />
              ))}
            </Breadcrumbs>
          </Header.LeftItem>
          {actions && <Header.RightItem>{actions}</Header.RightItem>}
        </Header>
      }
    />
  );
}

/** A page below a department. A wrong code and somebody else's department look the same. */
export function DepartmentPage({ code, path, actions, children }: Props) {
  const { me } = useAccess();
  const department = managedDepartments(me).find((one) => one.code === code);
  if (!me) return null;
  if (!department) return <NotFound />;
  return (
    <>
      <DepartmentHeader label={department.name.label} path={path} actions={actions?.(department)} />
      <ContentWrapper>{children(department)}</ContentWrapper>
    </>
  );
}
