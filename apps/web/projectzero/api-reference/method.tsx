// SPDX-License-Identifier: AGPL-3.0-only

import { Fragment } from "react";
import { cn } from "@plane/utils";
import type { TMethod } from "./types";

/** Reading, making, changing and deleting look as they do elsewhere in the app. */
const COLORS: Record<TMethod, string> = {
  GET: "text-info-primary",
  POST: "text-success-primary",
  PUT: "text-warning-primary",
  PATCH: "text-warning-primary",
  DELETE: "text-danger-primary",
};

export const Method = ({ method, className }: { method: TMethod; className?: string }) => (
  <span dir="ltr" className={cn("shrink-0 font-code font-semibold", COLORS[method], className)}>
    {method}
  </span>
);

/** A path that breaks before its slashes, where a line is too short for it. */
export const Path = ({ path, className }: { path: string; className?: string }) => (
  <span dir="ltr" className={cn("[overflow-wrap:anywhere]", className)}>
    {path
      .slice(1)
      .split("/")
      .map((part, at) => (
        // oxlint-disable-next-line react/no-array-index-key
        <Fragment key={at}>
          /{part}
          <wbr />
        </Fragment>
      ))}
  </span>
);
