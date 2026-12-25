// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { IconGlyph } from "@makeplane/propel/components/icon";
import {
  AddWorkItemOutline,
  AiStar1Outline,
  ApproverOutline,
  AutoReminderOutline,
  BracesOutline,
  ChatOutline,
  CheckDoneOutline,
  ClipboardOutline,
  ClockOutline,
  CloseCircleOutline,
  CodeOutline,
  DueDateOutline,
  EditOutline,
  FileSpreadsheetOutline,
  FilterOutline,
  GitBranchOutline,
  GlobeOutline,
  HierarchyOutline,
  InboxOutline,
  IntegrationsOutline,
  LoopOutline,
  MailOutline,
  PlayOutline,
  RestoreOutline,
  SearchOutline,
  SendOutline,
  StateOutline,
  StickyNoteOutline,
  StopCircleOutline,
  SubscribeOutline,
  TickCircleOutline,
  TriggerOutline,
  UserPlusOutline,
  VerifiedOutline,
  WebhooksOutline,
} from "@makeplane/propel/icons";
import { cn } from "@plane/utils";
import type { Kind } from "./model";

/** The names that the server gives to the pictures of its steps. */
const ICONS: Record<string, IconGlyph> = {
  "alarm-clock": AutoReminderOutline,
  ban: CloseCircleOutline,
  "badge-check": VerifiedOutline,
  bell: InboxOutline,
  "bell-plus": SubscribeOutline,
  braces: BracesOutline,
  "calendar-plus": DueDateOutline,
  "calendar-clock": DueDateOutline,
  "circle-check": TickCircleOutline,
  "circle-dot": StateOutline,
  "clipboard-list": ClipboardOutline,
  clock: ClockOutline,
  code: CodeOutline,
  filter: FilterOutline,
  globe: GlobeOutline,
  "list-checks": CheckDoneOutline,
  mail: MailOutline,
  "message-circle": ChatOutline,
  "message-square": ChatOutline,
  "message-square-text": ChatOutline,
  "mouse-pointer-click": PlayOutline,
  "octagon-x": StopCircleOutline,
  pencil: EditOutline,
  plug: IntegrationsOutline,
  repeat: LoopOutline,
  "rotate-ccw": RestoreOutline,
  search: SearchOutline,
  send: SendOutline,
  sheet: FileSpreadsheetOutline,
  signpost: HierarchyOutline,
  slack: ChatOutline,
  sparkles: AiStar1Outline,
  split: GitBranchOutline,
  "square-plus": AddWorkItemOutline,
  stamp: ApproverOutline,
  "sticky-note": StickyNoteOutline,
  "table-2": FileSpreadsheetOutline,
  "text-search": SearchOutline,
  "user-plus": UserPlusOutline,
  webhook: WebhooksOutline,
};
const TINTS: Record<string, string> = {
  triggers: "bg-accent-subtle text-accent-primary",
  tasks: "bg-label-indigo-bg text-label-indigo-icon",
  requests: "bg-label-purple-bg text-label-purple-icon",
  people: "bg-label-orange-bg text-label-orange-icon",
  logic: "bg-label-grey-bg text-label-grey-icon",
  web: "bg-label-emerald-bg text-label-emerald-icon",
  apps: "bg-label-pink-bg text-label-pink-icon",
  ai: "bg-label-yellow-bg text-label-yellow-icon",
};

type Props = {
  kind: Pick<Kind, "icon" | "group" | "trigger"> | undefined;
  size?: "xs" | "sm" | "md";
  className?: string;
};

/** The picture of a step. What starts an automation is round, everything else is square. */
export function StepIcon({ kind, size = "md", className }: Props) {
  const Glyph = ICONS[kind?.icon ?? ""] ?? TriggerOutline;
  return (
    <span
      aria-hidden="true"
      className={cn(
        "grid shrink-0 place-items-center",
        { xs: "size-4", sm: "size-6", md: "size-7" }[size],
        kind?.trigger ? "rounded-full" : size === "xs" ? "rounded-xs" : "rounded-md",
        TINTS[kind?.group ?? ""] ?? TINTS.logic,
        className
      )}
    >
      <Glyph className={{ xs: "size-3", sm: "size-3.5", md: "size-4" }[size]} />
    </span>
  );
}
