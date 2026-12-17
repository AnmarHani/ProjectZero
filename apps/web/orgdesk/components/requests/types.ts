// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssue, TLogoProps } from "@plane/types";
import type { TForm } from "@/orgdesk/components/forms/types";
import type { TName } from "@/orgdesk/services/me.service";

/** In the order a request can pass through them. */
export const REQUEST_STATUSES = [
  "draft",
  "waiting_for_approval",
  "changes_requested",
  "open",
  "in_progress",
  "waiting_for_requester",
  "resolved",
  "closed",
  "rejected",
  "cancelled",
] as const;
export type TRequestStatus = (typeof REQUEST_STATUSES)[number];

/** Whose move it is, for the person who sent it. */
export const REQUEST_STAGES = ["needs_you", "under_way", "closed", "draft"] as const;

export type TPerson = { id: string; display_name: string };

/** A request in the shape of Plane's work item. What only a request has is under `od`. Texts are in the reader's
 * language. */
export type TRequestRow = Pick<
  TIssue,
  | "id"
  | "name"
  | "state_id"
  | "priority"
  | "sequence_id"
  | "project_id"
  | "assignee_ids"
  | "start_date"
  | "target_date"
  | "created_at"
  | "updated_at"
  | "created_by"
  | "type_id"
  | "label_ids"
  | "sub_issues_count"
  | "attachment_count"
  | "link_count"
> & {
  od: {
    number: string;
    /** `phrase` is the label with the approval step, if it waits for one. */
    status: { standard: TRequestStatus; label: string; phrase: string };
    group: (typeof REQUEST_STAGES)[number];
    type: { id: string; label: string; icon: TLogoProps };
    department: { id: string; code: string; label: string };
    requester: TPerson | null;
    waiting_for: TPerson[];
    /** Where it is while it waits for approval. */
    step: { number: number; of: number; name: string } | null;
    cycle: number;
  };
};

export type TRequestPage<TRow = TRequestRow> = { results: TRow[]; next_cursor: string | null };

/** A request in the list of those who resolve requests. `unassigned`: nobody has taken it. */
export type TResolveRow = Omit<TRequestRow, "od"> & {
  od: Omit<TRequestRow["od"], "group"> & { group: "mine" | "unassigned"; can_take: boolean };
};

/** A key of `od.actions`. The server adds more with time; one that has no component yet is not shown. */
export type TRequestAction = "edit" | "submit" | "cancel" | (string & {});

export type TStopState = "finished" | "current" | "not_started" | "skipped" | "sent_back" | "rejected";

/** What an approver decided. It never changes. */
export type TDecision = {
  by: TPerson | null;
  decision: "approve" | "reject" | "send_back";
  /** Empty only for an approval. */
  comment: string;
  at: string;
};

/** A request with the one time that the reader was asked to decide on it. */
export type TApprovalRow = Omit<TRequestRow, "od"> & {
  od: TRequestRow["od"] & {
    assignment: {
      id: string;
      step: { number: number; of: number; name: string };
      waiting_since: string;
      /** Once the reader has decided. */
      decision?: Omit<TDecision, "by">;
    };
  };
};

export type TMyAssignment = { id: string; step_number: number; step_name: string };

export type TRouteStep = {
  kind: "step";
  number: number;
  name: TName;
  rule: "any" | "all";
  state: TStopState;
  skip_reason: string | null;
  /** Nobody of those who were named could be asked, so the managers are. */
  flagged: boolean;
  since: string | null;
  approvers: (TPerson & { state: "upcoming" | "waiting" | "decided" | "superseded" | "removed" | "cancelled" })[];
  decisions: TDecision[];
  progress: { approved: number; of: number };
};

/** A place on the way of a request, in the order it passes them. */
export type TRouteStop =
  | { kind: "submitted"; state: TStopState; at: string; by: TPerson | null }
  | TRouteStep
  | { kind: "work" | "done"; state: TStopState };

export type TRequestReaders = {
  groups: {
    kind: "you" | "requester" | "approvers" | "resolvers" | "managers" | "viewers";
    /** `count` is how many people a group or a department stands for. */
    items: { label: string; count: number | null }[];
  }[];
  admins_can_read: boolean;
};

export type TRequestAnswer = {
  key: string;
  field_id: string;
  type: TForm["sections"][number]["questions"][number]["type"];
  label: string;
  value: string | boolean | null;
  /** The answer as text: the label of a choice, "Yes" or "No" for a box, nothing without an answer. */
  display: string;
};

export type TRequestDetail = Omit<TRequestRow, "od"> & {
  description_html: string;
  od: TRequestRow["od"] & {
    answers: { section: string; items: TRequestAnswer[] }[];
    /** Only while the reader may change the answers. */
    form: TForm | null;
    /** Empty before it is sent. */
    route: TRouteStop[];
    readers: TRequestReaders;
    actions: TRequestAction[];
    /** While the reader is asked to decide. */
    my_assignment: TMyAssignment | null;
    submitted_at: string | null;
    opened_at: string | null;
    resolved_at: string | null;
    closed_at: string | null;
    /** Whom the reader may give it to. */
    assignable: TPerson[];
    /** What the reader may set by hand now, the present status included. */
    statuses: Omit<TRequestRow["od"]["status"], "phrase">[];
    type_version: number;
    /** Null when the requester sent it. */
    submitted_by: TPerson | null;
  };
};

/** Our tabs on "Your work" that a person has or has not. `count` is what waits for the person there. */
export type TWorkTab = { key: "requests" | "to-resolve" | "approvals"; count: number | null };
