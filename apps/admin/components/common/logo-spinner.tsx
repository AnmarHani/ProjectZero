/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(A2) begin
import { CircularBarSpinner } from "@plane/blocks/spinner";

/** Plane's is its own logo, moving. */
export function LogoSpinner() {
  return (
    <div className="flex items-center justify-center text-secondary">
      <CircularBarSpinner height="28px" width="28px" />
    </div>
  );
}
// PROJECTZERO-PATCH(A2) end
