/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { Link, useSearchParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { DocumentationOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useProject } from "@/hooks/store/use-project";
import { DirectoryControls } from "@/projectzero/components/directory-controls";
import { projectsOf } from "@/projectzero/places/tree";
import { useTree } from "@/projectzero/places/use-tree";
import { CreateDocDialog } from "./create-dialog";
import { changeDocQuery, docProjects, libraryHref, readDocQuery } from "./directory";
import type { TDocQuery } from "./directory";
import { DocsList } from "./list";

export const DocsDirectory = observer(function DocsDirectory({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const query = readDocQuery(params);
  const title = t("pz-docs:title");
  const { tree, error } = useTree();
  const { getPartialProjectById } = useProject();
  const { libraries, destinations } = docProjects(tree && !error ? projectsOf(tree) : [], getPartialProjectById);
  const [creating, setCreating] = useState(false);
  const change = (patch: Partial<TDocQuery>) =>
    setParams(changeDocQuery(query, patch), { replace: patch.q !== undefined, preventScrollReset: true });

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
                      label={title}
                      icon={<DocumentationOutline className="size-4 text-tertiary" />}
                      isLast
                    />
                  }
                  isLast
                />
              </Breadcrumbs>
            </Header.LeftItem>
            {destinations.size > 0 && (
              <Header.RightItem>
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t("pz-docs:new")}
                  onClick={() => setCreating(true)}
                />
              </Header.RightItem>
            )}
          </Header>
        }
      />
      <div className="flex h-full min-h-0 w-full flex-col overflow-hidden">
        <DirectoryControls
          query={query}
          change={change}
          projectIds={libraries}
          tabLabel={t("pz-docs:tabs.label")}
          searchLabel={t("pz-docs:search")}
          tabName={(tab) => t(`pz-docs:tabs.${tab}`)}
        >
          {query.project && libraries.has(query.project) && (
            <Link
              className="py-2 text-body-sm-medium text-link-primary hover:underline"
              to={libraryHref(workspaceSlug, query.project)}
            >
              {t("pz-docs:library")}
            </Link>
          )}
        </DirectoryControls>
        <ContentWrapper>
          <DocsList workspaceSlug={workspaceSlug} query={query} change={change} />
        </ContentWrapper>
      </div>
      {creating && (
        <CreateDocDialog
          workspaceSlug={workspaceSlug}
          destinations={destinations}
          initialProject={query.project}
          onClose={() => setCreating(false)}
        />
      )}
    </>
  );
});
