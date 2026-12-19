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

// ORGDESK-PATCH(W34) begin
const OrgdeskAssistantRoot = lazy(() =>
  import("@/orgdesk/assistant/root").then((module) => ({ default: module.OrgdeskAssistantRoot }))
);
// ORGDESK-PATCH(W34) end
// ORGDESK-PATCH(W35) begin
const OrgdeskStickiesRoot = lazy(() =>
  import("@/orgdesk/stickies/root").then((module) => ({ default: module.OrgdeskStickiesRoot }))
);
// ORGDESK-PATCH(W35) end
// ORGDESK-PATCH(WM2) begin
const OrgdeskMeetingsEndedRoot = lazy(() =>
  import("@/orgdesk/meetings/ended-window").then((module) => ({ default: module.OrgdeskMeetingsEndedRoot }))
);
// ORGDESK-PATCH(WM2) end
// ORGDESK-PATCH(WT3) begin
const OrgdeskSaveAsTemplateRoot = lazy(() =>
  import("@/orgdesk/templates/save-dialog").then((module) => ({ default: module.OrgdeskSaveAsTemplateRoot }))
);
// ORGDESK-PATCH(WT3) end
// ORGDESK-PATCH(WS6) begin
const OrgdeskPeopleAndRolesRoot = lazy(() =>
  import("@/orgdesk/access/people-and-roles/people-and-roles-window").then((module) => ({
    default: module.OrgdeskPeopleAndRolesRoot,
  }))
);
// ORGDESK-PATCH(WS6) end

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
      <OrgdeskAssistantRoot /> {/* ORGDESK-PATCH(W34) */}
      <OrgdeskStickiesRoot /> {/* ORGDESK-PATCH(W35) */}
      <OrgdeskMeetingsEndedRoot /> {/* ORGDESK-PATCH(WM2) */}
      <OrgdeskSaveAsTemplateRoot /> {/* ORGDESK-PATCH(WT3) */}
      <OrgdeskPeopleAndRolesRoot /> {/* ORGDESK-PATCH(WS6) */}
    </Suspense>
  );
});
