/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// ORGDESK-PATCH(W6) begin
import type * as React from "react";
import { OrgdeskBrandLogo } from "./orgdesk-logo";

export type PlaneLockupProps = React.ComponentPropsWithoutRef<"svg">;

/** The organization's logo stands wherever Plane shows its own. */
export function PlaneLockup({ height, className }: PlaneLockupProps) {
  return <OrgdeskBrandLogo height={height} className={className} />;
}
// ORGDESK-PATCH(W6) end
