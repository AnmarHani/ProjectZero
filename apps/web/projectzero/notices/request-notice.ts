// SPDX-License-Identifier: AGPL-3.0-only

import { ChatOutline, SubscribeOutline } from "@makeplane/propel/icons";
import { STATUS_LOOKS } from "@/projectzero/components/requests/status-chip";
import type { TLook } from "@/projectzero/components/requests/status-chip";

/** The icon of a notice in the inbox: the status that the notice is about, with the look it has everywhere. */
export const REQUEST_NOTICE_ICONS: Record<string, TLook> = {
  "request.approval_needed": STATUS_LOOKS.waiting_for_approval,
  "request.no_approver": STATUS_LOOKS.waiting_for_approval,
  "request.changes_requested": STATUS_LOOKS.changes_requested,
  "request.rejected": STATUS_LOOKS.rejected,
  "request.approved": STATUS_LOOKS.open,
  "request.in_queue": STATUS_LOOKS.open,
  "request.assigned": STATUS_LOOKS.in_progress,
  "request.progress": STATUS_LOOKS.in_progress,
  "request.answer_needed": STATUS_LOOKS.waiting_for_requester,
  "request.confirm_needed": STATUS_LOOKS.resolved,
  "request.cancelled": STATUS_LOOKS.cancelled,
  "request.target_near": STATUS_LOOKS.in_progress,
  "request.target_missed": STATUS_LOOKS.in_progress,
  "request.sent_for_you": STATUS_LOOKS.open,
  "request.deletion_asked": STATUS_LOOKS.waiting_for_approval,
  "request.deletion": STATUS_LOOKS.cancelled,
  "request.comment": { icon: ChatOutline, color: "text-tertiary" },
};

/** For every kind without one of its own. */
export const NOTICE_ICON: TLook = { icon: SubscribeOutline, color: "text-tertiary" };
