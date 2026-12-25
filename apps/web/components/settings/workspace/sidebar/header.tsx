/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { ArrowNarrowLeftOutline } from "@makeplane/propel/icons";
import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Icon } from "@makeplane/propel/components/icon";
import { WorkspaceAvatar } from "@makeplane/propel/components/workspace-avatar";
import { getFileURL, useBrand } from "@plane/utils";
// hooks
import { useUserPermissions } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { useWorkspace } from "@/hooks/store/use-workspace";

export const WorkspaceSettingsSidebarHeader = observer(function WorkspaceSettingsSidebarHeader() {
  // router
  const router = useAppRouter();
  // store hooks
  const { getWorkspaceRoleByWorkspaceSlug } = useUserPermissions();
  const { currentWorkspace } = useWorkspace();
  // derived values
  const currentWorkspaceRole = currentWorkspace?.slug
    ? getWorkspaceRoleByWorkspaceSlug(currentWorkspace.slug)
    : undefined;
  // translation
  const { t } = useTranslation();
  const { favicon_url } = useBrand(); // PROJECTZERO-PATCH(W15)

  if (!currentWorkspaceRole) return null;

  return (
    <div className="sticky top-0 z-[1] shrink-0 bg-surface-1 pb-1.5">
      <div className="flex items-center gap-2 py-3 pr-5 pl-4 text-body-md-medium">
        <IconButton
          variant="tertiary"
          size="sm"
          icon={
            <Icon
              icon={<ArrowNarrowLeftOutline className="pz-mirror-inline" aria-hidden focusable={false} />}
              size="sm"
            />
          } // PROJECTZERO-PATCH(W11)
          aria-label={t("back_to_workspace")}
          onClick={() => router.push(`/${currentWorkspace?.slug}/`)}
        />
        {/* PROJECTZERO-PATCH(W15) */}
        <p className="truncate">{t("pz-settings:title")}</p>
      </div>
      <div className="mt-1.5 flex items-center justify-between gap-2 px-5 py-0.5">
        <div className="flex min-w-0 items-center gap-2 truncate">
          {/* PROJECTZERO-PATCH(W15): the browser icon, because "General" has no second picture to upload */}
          <WorkspaceAvatar size="lg" src={getFileURL(favicon_url ?? "")} alt={currentWorkspace?.name} />
          <div className="min-w-0 truncate">
            <p className="truncate text-body-sm-medium">{currentWorkspace?.name}</p>
            {/* PROJECTZERO-PATCH(W15): no line with the role. Nobody has one of Plane's any more */}
          </div>
        </div>
      </div>
    </div>
  );
});
