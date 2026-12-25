// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import { useParams } from "react-router";
import { TemplatesOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";

export function Shell({
  title,
  template,
  children,
}: {
  title: string;
  template?: { id: string | null; label: string };
  children: ReactNode;
}) {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const home = `/${workspaceSlug}/templates`;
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
                      label={t("pz-templates:title")}
                      icon={<TemplatesOutline className="size-4 text-tertiary" />}
                      href={home}
                    />
                  }
                />
                {template && (
                  <Breadcrumbs.Item
                    component={
                      <BreadcrumbLink
                        label={template.label}
                        href={template.id ? home + "/" + template.id : undefined}
                      />
                    }
                  />
                )}
                <Breadcrumbs.Item component={<BreadcrumbLink label={title} isLast />} />
              </Breadcrumbs>
            </Header.LeftItem>
          </Header>
        }
      />
      <section className="flex h-full min-h-0 w-full flex-col gap-4 overflow-auto px-6 py-5">
        <h1 className="text-h5-medium text-primary">{title}</h1>
        {children}
      </section>
    </>
  );
}
