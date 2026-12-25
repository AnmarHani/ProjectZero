/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
// components
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
// hooks
import { useWorkspace } from "@/hooks/store/use-workspace";
import { PeoplePage } from "@/projectzero/people/people-page"; // PROJECTZERO-PATCH(W16)
// local imports
import { MembersWorkspaceSettingsHeader } from "./header";

function WorkspaceMembersSettingsPage() {
  const { currentWorkspace } = useWorkspace();
  const { t } = useTranslation();
  const title = t("workspace_settings.settings.members.title");
  const pageTitle = currentWorkspace?.name ? `${currentWorkspace.name} - ${title}` : undefined;

  return (
    <SettingsContentWrapper header={<MembersWorkspaceSettingsHeader />} hugging>
      <PageHead title={pageTitle} />
      <PeoplePage />
    </SettingsContentWrapper>
  );
}

export default observer(WorkspaceMembersSettingsPage);
