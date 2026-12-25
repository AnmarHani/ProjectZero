// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { ProjectPageService } from "@/services/page/project-page.service";
import type { TDocumentReference } from "../text-variables";

const pages = new ProjectPageService();

/** Resolve a project page with the reader's permissions. A title never becomes part of the shared template. */
export const DocumentLink = observer(function DocumentLink({ projectId, pageId }: TDocumentReference) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams<{ workspaceSlug: string }>();
  const { data: user } = useUser();
  const { data, error, isValidating } = useSWR(
    workspaceSlug && user ? ["pz-widget-doc", user.id, workspaceSlug, projectId, pageId] : null,
    async () => {
      try {
        const page = await pages.fetchById(workspaceSlug, projectId, pageId, false);
        return page?.id === pageId && !page.archived_at ? { name: page.name } : null;
      } catch {
        // Clear an earlier title even when the page service rejects without a response body.
        return null;
      }
    },
    { revalidateOnMount: true, keepPreviousData: false, shouldRetryOnError: false, dedupingInterval: 0 }
  );
  if (isValidating) return <span aria-busy>…</span>;
  if (error || !data) return <span className="text-tertiary">{t("pz-dashboards:presets.no_doc")}</span>;
  return (
    <Link href={`/${workspaceSlug}/projects/${projectId}/pages/${pageId}`} className="text-accent-primary underline">
      <bdi>{data.name || t("pz-department-home:pins.untitled")}</bdi>
    </Link>
  );
});
