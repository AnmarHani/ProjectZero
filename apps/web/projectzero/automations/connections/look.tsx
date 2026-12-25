// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import {
  ChatOutline,
  GlobeOutline,
  KeyOutline,
  TickCircleFilled,
  WarningTriangleFilled,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import GoogleLogo from "@/app/assets/logos/google-logo.svg?url";
import SlackLogo from "@/app/assets/services/slack.png?url";
import type { Connection } from "../model";

const LOOKS: Record<string, ReactNode> = {
  google: <img src={GoogleLogo} alt="" className="size-4.5" />,
  slack: <img src={SlackLogo} alt="" className="size-4.5" />,
  microsoft: (
    <span className="grid grid-cols-2 gap-0.5">
      {["#f25022", "#7fba00", "#00a4ef", "#ffb900"].map((color) => (
        <span key={color} className="size-2" style={{ backgroundColor: color }} />
      ))}
    </span>
  ),
  teams: <ChatOutline className="size-4.5" />,
  bearer: <KeyOutline className="size-4.5" />,
  header: <KeyOutline className="size-4.5" />,
};

/** The picture of a service. */
export function KindIcon({ kind, size = "md" }: { kind: string; size?: "sm" | "md" }) {
  return (
    <span
      aria-hidden="true"
      dir="ltr"
      className={cn(
        "grid shrink-0 place-items-center text-secondary",
        size === "md" ? "size-9 rounded-md bg-layer-1" : "size-4.5"
      )}
    >
      {LOOKS[kind] ?? <GlobeOutline className="size-4.5" />}
    </span>
  );
}

/** Whether steps can use it, and what is missing otherwise. */
export function Standing({ row }: { row: Pick<Connection, "state" | "problem"> }) {
  const { t } = useTranslation();
  const isFine = row.state === "ok";
  return (
    <span className="flex min-w-0 items-start gap-1.5 text-body-xs-regular text-secondary">
      {isFine ? (
        <TickCircleFilled aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-success-primary" />
      ) : (
        <WarningTriangleFilled aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-warning-primary" />
      )}
      <span className="min-w-0 wrap-anywhere">
        {(row.state === "failed" && row.problem?.message) || t(`pz-automation:connections.state.${row.state}`)}
      </span>
    </span>
  );
}
