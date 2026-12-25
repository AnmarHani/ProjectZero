/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTheme } from "next-themes";
// plane imports
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import { Button } from "@makeplane/propel/components/button";
// assets
import ProjectDarkEmptyState from "@/app/assets/empty-state/project-settings/no-projects-dark.png?url";
import ProjectLightEmptyState from "@/app/assets/empty-state/project-settings/no-projects-light.png?url";
// hooks
import { useCommandPalette } from "@/hooks/store/use-command-palette";

function ProjectSettingsPage() {
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  // store hooks
  const { resolvedTheme } = useTheme();
  const { toggleCreateProjectModal } = useCommandPalette();
  // derived values
  const resolvedPath = resolvedTheme === "dark" ? ProjectDarkEmptyState : ProjectLightEmptyState;
  return (
    <div className="mx-auto flex h-full max-w-[480px] flex-col items-center justify-center gap-4">
      {/* PROJECTZERO-PATCH(W20) */}
      <img src={resolvedPath} alt={t("pz-screens:settings.no_projects.title")} />
      {/* PROJECTZERO-PATCH(W20) */}
      <div className="text-body-md-semibold text-tertiary">{t("pz-screens:settings.no_projects.title")}</div>
      <div className="text-center text-body-xs-regular text-tertiary">
        {/* PROJECTZERO-PATCH(W20) */}
        {t("pz-screens:settings.no_projects.text")}
      </div>
      <div className="flex gap-2">
        {/* PROJECTZERO-PATCH(W19): no link to Plane's site */}
        <Button
          variant="primary"
          size="sm"
          stretch="auto"
          label={t("workspace_projects.empty_state.general.primary_button.text")} // PROJECTZERO-PATCH(W20)
          onClick={() => toggleCreateProjectModal(true)}
        />
      </div>
    </div>
  );
}

export default observer(ProjectSettingsPage);
