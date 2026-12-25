/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useAppRouter } from "@/hooks/use-app-router";

type Props = {
  workspaceSlug: string;
  projectId?: string;
  retry?: () => void;
};

export function ViewUnavailable({ workspaceSlug, projectId, retry }: Props) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const title = retry ? t("pz-views:load_failed") : t("pz-views:closed");
  const back = projectId
    ? `/${workspaceSlug}/projects/${projectId}/views`
    : `/${workspaceSlug}/workspace-views/all-issues`;

  return (
    <>
      <PageHead title={title} />
      <EmptyStateDetailed
        align="center"
        assetKey="view"
        assetClassName="size-40"
        title={title}
        description={retry ? t("pz-common:try_again") : t("pz-views:closed_hint")}
        actions={[
          {
            label: retry ? t("common.retry") : projectId ? t("pz-views:back") : t("pz-shell:navigation.all_work_items"),
            variant: "primary",
            onClick: retry ?? (() => router.push(back)),
          },
        ]}
      />
    </>
  );
}
