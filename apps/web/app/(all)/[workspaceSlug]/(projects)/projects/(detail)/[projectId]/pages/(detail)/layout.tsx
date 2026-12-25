/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// component
import { Outlet } from "react-router";
import { useParams } from "next/navigation"; // PROJECTZERO-PATCH(W39)
import useSWR from "swr";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
// plane web hooks
import { EPageStoreType, usePageStore } from "@/hooks/store";
import { useUser } from "@/hooks/store/user"; // PROJECTZERO-PATCH(W39)
// local components
import type { Route } from "./+types/layout";
import { PageDetailsHeader } from "./header";

export default function ProjectPageDetailsLayout({ params }: Route.ComponentProps) {
  const { workspaceSlug, projectId } = params;
  // PROJECTZERO-PATCH(W39) begin: the title and editor use the same authorized detail response.
  const { pageId } = useParams();
  const { data: viewer } = useUser();
  const { fetchPagesList, fetchPageDetails } = usePageStore(EPageStoreType.PROJECT);
  const { data: pages, error: listError } = useSWR(
    viewer && ["project-doc-list", viewer.id, workspaceSlug, projectId],
    () => fetchPagesList(workspaceSlug, projectId),
    { dedupingInterval: 0 }
  );
  const { data: details, error } = useSWR(
    viewer && pageId && ["project-doc", viewer.id, workspaceSlug, projectId, pageId],
    () => fetchPageDetails(workspaceSlug, projectId, pageId?.toString() ?? "")
  );
  const authorized = Boolean(details && !error);
  // PROJECTZERO-PATCH(W39) end
  return (
    <>
      {/* PROJECTZERO-PATCH(W39) begin */}
      <AppHeader header={authorized ? <PageDetailsHeader pages={listError ? undefined : pages} /> : null} />
      <ContentWrapper>
        <Outlet context={{ authorized, failed: Boolean(error) } satisfies TProjectDocAccess} />
      </ContentWrapper>
      {/* PROJECTZERO-PATCH(W39) end */}
    </>
  );
}

export type TProjectDocAccess = { authorized: boolean; failed: boolean }; // PROJECTZERO-PATCH(W39)
