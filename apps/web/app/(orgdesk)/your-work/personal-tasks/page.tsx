// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Navigate } from "react-router";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import { PersonalTasksRoot } from "@/orgdesk/components/personal-tasks/root";
import type { Route } from "./+types/page";

/** On another person's address there is nothing to show, not even a refusal. */
function PersonalTasksPage({ params: { workspaceSlug, userId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  if (!currentUser) return null;
  if (currentUser.id !== userId) return <Navigate to={`/${workspaceSlug}/profile/${userId}/`} replace />;
  return (
    <>
      <PageHead title={t("od-personal:tab")} />
      <PersonalTasksRoot />
    </>
  );
}

export default observer(PersonalTasksPage);
