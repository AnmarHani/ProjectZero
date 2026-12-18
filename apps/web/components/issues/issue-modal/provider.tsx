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
import { useModalValues } from "@/orgdesk/components/item-fields/use-modal-values"; // ORGDESK-PATCH(W12)
// ORGDESK-PATCH(WM3) begin
import { OrgdeskWindowMeetingProvider, useWindowMeeting, withMeeting } from "@/orgdesk/meetings/window-meeting";
// ORGDESK-PATCH(WM3) end

export type TIssueModalProviderProps = {
  templateId?: string;
  dataForPreload?: Partial<TIssue>;
  allowedProjectIds?: string[];
  children: React.ReactNode;
};

export const IssueModalProvider = observer(function IssueModalProvider(props: TIssueModalProviderProps) {
  const { children, allowedProjectIds, dataForPreload } = props; // ORGDESK-PATCH(W12)
  // states
  const [selectedParentIssue, setSelectedParentIssue] = useState<ISearchIssueResponse | null>(null);
  // store hooks
  const { projectsWithCreatePermissions } = useUser();
  const customFields = useModalValues(dataForPreload); // ORGDESK-PATCH(W12)
  const meeting = useWindowMeeting(dataForPreload); // ORGDESK-PATCH(WM3)
  // derived values
  const projectIdsWithCreatePermissions = Object.keys(projectsWithCreatePermissions ?? {});

  return (
    <IssueModalContext.Provider
      // oxlint-disable-next-line react/jsx-no-constructed-context-values
      value={{
        allowedProjectIds: allowedProjectIds ?? projectIdsWithCreatePermissions,
        workItemTemplateId: null,
        setWorkItemTemplateId: () => {},
        isApplyingTemplate: false,
        setIsApplyingTemplate: () => {},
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
        // ORGDESK-PATCH(WM3) begin
        ...withMeeting(customFields, meeting), // ORGDESK-PATCH(W12)
        // ORGDESK-PATCH(WM3) end
      }}
    >
      <OrgdeskWindowMeetingProvider value={meeting}>{children}</OrgdeskWindowMeetingProvider> {/* ORGDESK-PATCH(WM3) */}
    </IssueModalContext.Provider>
  );
});
