/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(W19) begin
import { ProjectZeroSupportContact } from "@/projectzero/support/support-contact";

export function MaintenanceMessage() {
  return (
    <>
      <div className="flex flex-col gap-2.5">
        <h1 className="text-start text-h5-semibold text-primary">This app is not available right now</h1>
        <span className="text-start text-body-sm-medium text-secondary">
          Part of the server has not started. Try again in a few minutes. If you run the server, its container logs show
          the cause.
        </span>
      </div>
      <ProjectZeroSupportContact />
    </>
  );
}
// PROJECTZERO-PATCH(W19) end
