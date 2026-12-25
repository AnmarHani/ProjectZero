// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Navigate } from "react-router";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";

type Props = { params: { workspaceSlug: string; userId: string }; title: string; children: ReactNode };

/** A tab that each person has only for themselves. On another person's address there is nothing to show, not even a
 * refusal. */
export const OwnTab = observer(function OwnTab({ params: { workspaceSlug, userId }, title, children }: Props) {
  const { data: currentUser } = useUser();
  if (!currentUser) return null;
  if (currentUser.id !== userId) return <Navigate to={`/${workspaceSlug}/profile/${userId}/`} replace />;
  return (
    <>
      <PageHead title={title} />
      {children}
    </>
  );
});
