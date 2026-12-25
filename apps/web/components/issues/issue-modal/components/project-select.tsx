/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React from "react";
import { observer } from "mobx-react";
import type { Control } from "react-hook-form";
import { Controller } from "react-hook-form";
// plane imports
import { ETabIndices } from "@plane/constants";
// types
import type { TIssue } from "@plane/types";
import { getTabIndex } from "@plane/utils";
// components
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
// hooks
import { useIssueModal } from "@/hooks/context/use-issue-modal";
import { usePlatformOS } from "@/hooks/use-platform-os";
// PROJECTZERO-PATCH(W5) begin
import { ProjectZeroWorkPicker } from "@/projectzero/components/requests/new-request/work-picker";
import type { TNewWork } from "@/projectzero/components/requests/new-request/use-new-work";
// PROJECTZERO-PATCH(W5) end

type TIssueProjectSelectProps = {
  control: Control<TIssue>;
  disabled?: boolean;
  handleFormChange: () => void;
  work: TNewWork; // PROJECTZERO-PATCH(W5)
};

export const IssueProjectSelect = observer(function IssueProjectSelect(props: TIssueProjectSelectProps) {
  const { control, disabled = false, handleFormChange, work } = props; // PROJECTZERO-PATCH(W5)
  // store hooks
  const { isMobile } = usePlatformOS();
  // context hooks
  const { allowedProjectIds } = useIssueModal();

  const { getIndex } = getTabIndex(ETabIndices.ISSUE_FORM, isMobile);

  // PROJECTZERO-PATCH(W5) begin: the same chip, whose list also holds the request types and the personal task
  if (work.isForAll)
    return (
      <Controller
        control={control}
        name="project_id"
        rules={{ required: true }}
        render={({ field: { value, onChange } }) => (
          <ProjectZeroWorkPicker
            work={work}
            projectId={value}
            onProject={(projectId) => {
              onChange(projectId);
              handleFormChange();
            }}
            allowedProjectIds={allowedProjectIds}
            tabIndex={getIndex("project_id")}
          />
        )}
      />
    );
  // PROJECTZERO-PATCH(W5) end

  return (
    <Controller
      control={control}
      name="project_id"
      rules={{
        required: true,
      }}
      render={({ field: { value, onChange } }) => (
        <ProjectSelect
          value={value}
          onChange={(projectId) => {
            if (!projectId) return;
            onChange(projectId);
            handleFormChange();
          }}
          multiple={false}
          variant="pill-md"
          filterOption={(id) => allowedProjectIds.includes(id)}
          tabIndex={getIndex("project_id")}
          disabled={disabled}
        />
      )}
    />
  );
});
