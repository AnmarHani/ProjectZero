/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { useState } from "react";
import { observer } from "mobx-react";
// plane imports
import type { ISearchIssueResponse, TIssue } from "@plane/types";
// components
import { IssueModalContext } from "@/components/issues/issue-modal/context";
// hooks
import { useUser } from "@/hooks/store/user/user-user";
import { useModalValues } from "@/projectzero/components/item-fields/use-modal-values"; // PROJECTZERO-PATCH(W12)
import { WindowTeamProvider, useWindowTeam, withTeam } from "@/projectzero/team-work/window-team"; // PROJECTZERO-PATCH(WS3)
// PROJECTZERO-PATCH(WM3) begin
import { ProjectZeroWindowMeetingProvider, useWindowMeeting, withMeeting } from "@/projectzero/meetings/window-meeting";
// PROJECTZERO-PATCH(WM3) end

export type TIssueModalProviderProps = {
  templateId?: string;
  dataForPreload?: Partial<TIssue>;
  allowedProjectIds?: string[];
  startAsMeeting?: boolean; // PROJECTZERO-PATCH(WM3)
  children: React.ReactNode;
};

export const IssueModalProvider = observer(function IssueModalProvider(props: TIssueModalProviderProps) {
  const { children, allowedProjectIds, dataForPreload } = props; // PROJECTZERO-PATCH(W12)
  // PROJECTZERO-PATCH(WT2) begin
  const [workItemTemplateId, setWorkItemTemplateId] = useState<string | null>(props.templateId ?? null);
  const [isApplyingTemplate, setIsApplyingTemplate] = useState(false);
  // PROJECTZERO-PATCH(WT2) end
  // states
  const [selectedParentIssue, setSelectedParentIssue] = useState<ISearchIssueResponse | null>(null);
  // store hooks
  const { projectsWithCreatePermissions } = useUser();
  const customFields = useModalValues(dataForPreload); // PROJECTZERO-PATCH(W12)
  const team = useWindowTeam(); // PROJECTZERO-PATCH(WS3)
  const meeting = useWindowMeeting(dataForPreload, props.startAsMeeting); // PROJECTZERO-PATCH(WM3)
  // derived values
  const projectIdsWithCreatePermissions = Object.keys(projectsWithCreatePermissions ?? {});

  return (
    <IssueModalContext.Provider
      // oxlint-disable-next-line react/jsx-no-constructed-context-values
      value={{
        allowedProjectIds: allowedProjectIds ?? projectIdsWithCreatePermissions,
        // PROJECTZERO-PATCH(WT2) begin
        workItemTemplateId,
        setWorkItemTemplateId,
        isApplyingTemplate,
        setIsApplyingTemplate,
        // PROJECTZERO-PATCH(WT2) end
        selectedParentIssue,
        setSelectedParentIssue,
        issuePropertyValues: {},
        setIssuePropertyValues: () => {},
        issuePropertyValueErrors: {},
        setIssuePropertyValueErrors: () => {},
        getIssueTypeIdOnProjectChange: () => null,
        getActiveAdditionalPropertiesLength: () => 0,
        handlePropertyValuesValidation: () => true,
        handleCreateUpdatePropertyValues: () => Promise.resolve(),
        handleProjectEntitiesFetch: () => Promise.resolve(),
        handleTemplateChange: () => Promise.resolve(),
        handleConvert: () => Promise.resolve(),
        handleCreateSubWorkItem: () => Promise.resolve(),
        // PROJECTZERO-PATCH(WM3) begin
        ...withMeeting(withTeam(customFields, team), meeting), // PROJECTZERO-PATCH(WS3) // PROJECTZERO-PATCH(W12)
        // PROJECTZERO-PATCH(WM3) end
      }}
    >
      {/* PROJECTZERO-PATCH(WS3) begin */}
      <WindowTeamProvider value={team}>
        {/* PROJECTZERO-PATCH(WM3) */}
        <ProjectZeroWindowMeetingProvider value={meeting}>{children}</ProjectZeroWindowMeetingProvider>
      </WindowTeamProvider>
      {/* PROJECTZERO-PATCH(WS3) end */}
    </IssueModalContext.Provider>
  );
});
