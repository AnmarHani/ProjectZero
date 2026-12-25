// SPDX-License-Identifier: AGPL-3.0-only

import * as React from "react";
import { BLOCKED_STATE_COLOR } from "@plane/constants";

export type BlockedGroupIconProps = React.ComponentPropsWithoutRef<"svg">;

/** The status group Blocked: a ring with a horizontal bar. */
export function BlockedGroupIcon({
  className = "",
  color = BLOCKED_STATE_COLOR,
  height = "20",
  width = "20",
  ...rest
}: BlockedGroupIconProps) {
  return (
    <svg
      height={height}
      width={width}
      className={className}
      viewBox="0 0 16 16"
      xmlns="http://www.w3.org/2000/svg"
      {...rest}
    >
      <circle cx="8" cy="8" r="6" fill="none" stroke={color} strokeWidth="1.5" />
      <path d="M5 8h6" stroke={color} strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}
