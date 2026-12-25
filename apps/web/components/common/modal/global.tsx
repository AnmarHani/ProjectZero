/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { lazy, Suspense } from "react";
import { observer } from "mobx-react";

const ProfileSettingsModal = lazy(() =>
  import("@/components/settings/profile/modal").then((module) => ({
    default: module.ProfileSettingsModal,
  }))
);

// PROJECTZERO-PATCH(W34) begin
const ProjectZeroAssistantRoot = lazy(() =>
  import("@/projectzero/assistant/root").then((module) => ({ default: module.ProjectZeroAssistantRoot }))
);
// PROJECTZERO-PATCH(W34) end
// PROJECTZERO-PATCH(W35) begin
const ProjectZeroStickiesRoot = lazy(() =>
  import("@/projectzero/stickies/root").then((module) => ({ default: module.ProjectZeroStickiesRoot }))
);
// PROJECTZERO-PATCH(W35) end
// PROJECTZERO-PATCH(WM2) begin
const ProjectZeroMeetingsEndedRoot = lazy(() =>
  import("@/projectzero/meetings/ended-window").then((module) => ({ default: module.ProjectZeroMeetingsEndedRoot }))
);
// PROJECTZERO-PATCH(WM2) end
// PROJECTZERO-PATCH(WT3) begin
const ProjectZeroSaveAsTemplateRoot = lazy(() =>
  import("@/projectzero/templates/save-dialog").then((module) => ({ default: module.ProjectZeroSaveAsTemplateRoot }))
);
// PROJECTZERO-PATCH(WT3) end
// PROJECTZERO-PATCH(WS6) begin
const ProjectZeroPeopleAndRolesRoot = lazy(() =>
  import("@/projectzero/access/people-and-roles/people-and-roles-window").then((module) => ({
    default: module.ProjectZeroPeopleAndRolesRoot,
  }))
);
// PROJECTZERO-PATCH(WS6) end

type TGlobalModalsProps = {
  workspaceSlug: string;
};

/**
 * GlobalModals component manages all workspace-level modals across Plane applications.
 *
 * This includes:
 * - Profile settings modal
 */
export const GlobalModals = observer(function GlobalModals(_props: TGlobalModalsProps) {
  return (
    <Suspense fallback={null}>
      <ProfileSettingsModal />
      <ProjectZeroAssistantRoot /> {/* PROJECTZERO-PATCH(W34) */}
      <ProjectZeroStickiesRoot /> {/* PROJECTZERO-PATCH(W35) */}
      <ProjectZeroMeetingsEndedRoot /> {/* PROJECTZERO-PATCH(WM2) */}
      <ProjectZeroSaveAsTemplateRoot /> {/* PROJECTZERO-PATCH(WT3) */}
      <ProjectZeroPeopleAndRolesRoot /> {/* PROJECTZERO-PATCH(WS6) */}
    </Suspense>
  );
});
