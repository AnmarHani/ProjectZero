/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { setToast } from "@plane/blocks/toast";
// components
import { DataTable } from "@/components/common/data-table";
// hooks
import { useMember } from "@/hooks/store/use-member";
import { useUser, useUserPermissions } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { AccessExplainer } from "@/orgdesk/access/access-explainer";
import { useProjectAccess } from "@/orgdesk/access/use-project-access";
// plane web imports
import { useProjectColumns } from "@/components/projects/settings/useProjectColumns";
import type { RowData } from "@/components/projects/settings/useProjectColumns";
// store
import type { IProjectMemberDetails } from "@/store/member/project/base-project-member.store";
// local imports
import { ConfirmProjectMemberRemove } from "./confirm-project-member-remove";

type Props = {
  memberDetails: (IProjectMemberDetails | null)[];
  projectId: string;
  workspaceSlug: string;
};

export const ProjectMemberListItem = observer(function ProjectMemberListItem(props: Props) {
  const { memberDetails, projectId, workspaceSlug } = props;
  // router
  const router = useAppRouter();
  // store hooks
  const { leaveProject } = useUserPermissions();
  const { data: currentUser } = useUser();
  const {
    getUserDetails,
    project: { removeMemberFromProject },
  } = useMember();
  const { reload } = useProjectAccess(workspaceSlug, projectId);
  // helper hooks
  const { columns, removeMemberModal, setRemoveMemberModal, whyId, setWhyId } = useProjectColumns({
    projectId,
    workspaceSlug,
  });

  const handleRemove = async (memberId: string) => {
    if (!workspaceSlug || !projectId || !memberId) return;

    if (memberId === currentUser?.id) {
      await leaveProject(workspaceSlug.toString(), projectId.toString())
        // oxlint-disable-next-line promise/always-return
        .then(async () => {
          router.push(`/${workspaceSlug}/projects`);
        })
        .catch((err) => {
          setToast({
            type: "error",
            title: "You can’t leave this project yet.",
            message: err?.error || "Something went wrong. Please try again.",
          });
        });
    } else
      // ORGDESK-PATCH(W17): a group may still bring the person in; our server says in `message` why it refused
      await removeMemberFromProject(workspaceSlug.toString(), projectId.toString(), memberId)
        .then(reload)
        .catch((err) =>
          setToast({
            type: "error",
            title: "You can't remove the member from this project yet.",
            message: err?.message || err?.error || "Something went wrong. Please try again.",
          })
        );
  };

  if (!memberDetails) return null;
  return (
    <>
      {removeMemberModal && (
        <ConfirmProjectMemberRemove
          isOpen={removeMemberModal !== null}
          onClose={() => setRemoveMemberModal(null)}
          data={{ id: removeMemberModal.member.id, display_name: removeMemberModal.member.display_name || "" }}
          onSubmit={() => handleRemove(removeMemberModal.member.id)}
        />
      )}
      {whyId && (
        <AccessExplainer
          person={{ id: whyId, name: getUserDetails(whyId)?.display_name ?? "" }}
          place={{ project: projectId }}
          onClose={() => setWhyId(null)}
        />
      )}
      <DataTable<RowData>
        columns={columns}
        // The store rows carry an `IUserLite` member while the columns read the `IWorkspaceMember`
        // fields they share; the legacy table erased this with `any`.
        data={
          (memberDetails?.filter((member): member is IProjectMemberDetails => member !== null) ??
            []) as unknown as RowData[]
        }
        keyExtractor={(rowData) => rowData?.member.id ?? ""}
      />
    </>
  );
});
