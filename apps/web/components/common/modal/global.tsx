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
    </Suspense>
  );
});
