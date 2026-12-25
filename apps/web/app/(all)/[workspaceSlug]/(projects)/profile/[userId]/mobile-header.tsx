/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(W38) begin
import { ProfileIssuesFilter } from "@/components/profile/profile-issues-filter";

export function ProfileIssuesMobileHeader() {
  return (
    <div className="flex justify-evenly border-b border-subtle py-2 md:hidden">
      <ProfileIssuesFilter />
    </div>
  );
}
// PROJECTZERO-PATCH(W38) end
