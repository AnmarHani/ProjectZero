// SPDX-License-Identifier: AGPL-3.0-only

import * as React from "react";

export type BlockedGroupIconProps = React.ComponentPropsWithoutRef<"svg">;

/** The status group Blocked (FR-37.1): a full circle with a bar across, as a road that is closed. */
export function BlockedGroupIcon({
  className = "",
  color = "#E5484D",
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
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M8 15C11.866 15 15 11.866 15 8C15 4.13401 11.866 1 8 1C4.13401 1 1 4.13401 1 8C1 11.866 4.13401 15 8 15ZM4.75 7.25C4.33579 7.25 4 7.58579 4 8C4 8.41421 4.33579 8.75 4.75 8.75H11.25C11.6642 8.75 12 8.41421 12 8C12 7.58579 11.6642 7.25 11.25 7.25H4.75Z"
        fill={color}
      />
    </svg>
  );
}
