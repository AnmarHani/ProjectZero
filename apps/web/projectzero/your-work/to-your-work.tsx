// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Navigate, useParams } from "react-router";
import { useUser } from "@/hooks/store/user";

/** Leads to the signed-in person's own "Your work", or to one of its tabs. */
export const ToYourWork = observer(function ToYourWork({ tab = "" }: { tab?: string }) {
  const { workspaceSlug } = useParams();
  const { data: currentUser } = useUser();
  if (!currentUser) return null;
  return <Navigate to={`/${workspaceSlug}/profile/${currentUser.id}/${tab}`} replace />;
});
