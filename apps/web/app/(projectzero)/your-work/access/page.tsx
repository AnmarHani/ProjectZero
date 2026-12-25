// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Navigate } from "react-router";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useMember } from "@/hooks/store/use-member";
import { useUser } from "@/hooks/store/user";
import { AccessReasons } from "@/projectzero/access/access-explainer";
import { useAccess } from "@/projectzero/store/use-access";
import type { Route } from "./+types/page";

/** Why another person has access, for whoever may see it. Elsewhere there is nothing to show, not even a refusal. */
function AccessPage({ params: { workspaceSlug, userId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { isLoading, can } = useAccess();
  const { getUserDetails } = useMember();
  if (!currentUser || isLoading) return null;
  if (currentUser.id === userId || !can("org.access.manage"))
    return <Navigate to={`/${workspaceSlug}/profile/${userId}/`} replace />;
  return (
    <>
      <PageHead title={t("pz-access:why.tab")} />
      <div className="vertical-scrollbar scrollbar-md h-full overflow-y-auto px-5 pt-5 md:px-9">
        <AccessReasons
          person={{ id: userId, name: getUserDetails(userId)?.display_name ?? "" }}
          place={{ organization: true }}
        />
      </div>
    </>
  );
}

export default observer(AccessPage);
