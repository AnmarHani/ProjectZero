// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssue, TLogoProps, TStateGroups } from "@plane/types";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TForm } from "@/projectzero/components/forms/types";
import type { TQuestionType } from "@/projectzero/components/request-types/types";
import type { TFieldConfig, TFieldValue, TFileValue } from "@/projectzero/fields/types";
import type { TFileLimits } from "@/projectzero/fields/uploads";
import type { TName } from "@/projectzero/services/me.service";
import type { TPortalStep } from "@/projectzero/services/portal.service";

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

/** A request in the shape of Plane's work item. What only a request has is under `pz`. Texts are in the reader's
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
  pz: {
    number: string;
    /** `phrase` is the label with the approval step, if it waits for one. */
    status: { standard: TRequestStatus; label: string; phrase: string };
    group: (typeof REQUEST_STAGES)[number];
    type: { id: string; label: string; icon: TLogoProps };
    department: { id: string; code: string; label: string };
    team?: { id: string; label: string } | null;
    assignees?: TPerson[];
    requester: TPerson | null;
    waiting_for: TPerson[];
    /** Where it is while it waits for approval. */
    step: { number: number; of: number; name: string; late_minutes?: number | null } | null;
    /** On its page, the time target that its row in the department shows. */
    target?: { kind: "respond" | "resolve"; state: string; minutes: number } | null;
    cycle: number;
  };
};

export type TRequestPage<TRow = TRequestRow> = { results: TRow[]; next_cursor: string | null };

/** A request in the list of those who resolve requests. `unassigned`: nobody has taken it. */
export type TResolveRow = Omit<TRequestRow, "pz"> & {
  pz: Omit<TRequestRow["pz"], "group"> & { group: "mine" | "unassigned"; can_take: boolean };
};

/** A key of `pz.actions`. The server adds more with time; one that has no component yet is not shown. */
export type TRequestAction = "edit" | "submit" | "cancel" | (string & {});

export type TStopState = "finished" | "current" | "not_started" | "skipped" | "sent_back" | "rejected";

/** What an approver decided. It never changes. */
export type TDecision = {
  by: TPerson | null;
  /** The approver on leave for whom they decided. */
  for?: TPerson | null;
  /** The others of the step for whom it counts too. */
  also_counts_for?: TPerson[];
  decision: "approve" | "reject" | "send_back";
  /** Empty only for an approval. */
  comment: string;
  at: string;
};

/** A request with the one time that the reader was asked to decide on it. */
export type TApprovalRow = Omit<TRequestRow, "pz"> & {
  pz: TRequestRow["pz"] & {
    assignment: {
      id: string;
      step: { number: number; of: number; name: string };
      waiting_since: string;
      /** The approver on leave in whose place the reader decides, and the last day of the leave. */
      for: (TPerson & { until: string | null }) | null;
      /** Once the reader has decided. */
      decision?: Pick<TDecision, "decision" | "comment" | "at">;
    };
  };
};

export type TMyAssignment = { id: string; step_number: number; step_name: string; for?: TPerson | null };

export type TStepAssignmentRole = "approver" | "alternative" | "managers" | "fallback" | "stand_in";

/** Conditions that all hold, and what they ask about by name. */
export type TSkipReason = {
  only_when: TConditionTree;
  operands: {
    key: string;
    type: TQuestionType;
    label: string;
    config: TFieldConfig;
    options: { id: string; label: string }[];
  }[];
};

export type TRouteStep = {
  kind: "step";
  number: number;
  name: TName;
  rule: "any" | "all";
  state: TStopState;
  /** Null also when the reason would tell the reader more than they may know. */
  skip_reason: TSkipReason | null;
  /** Nobody of those who were named could be asked, so the managers are. */
  flagged: boolean;
  since: string | null;
  approvers: (TPerson & {
    state: "upcoming" | "waiting" | "decided" | "superseded" | "removed" | "cancelled";
    as?: TStepAssignmentRole;
    /** Who can decide in their place now. */
    stand_in?: TPerson | null;
  })[];
  decisions: TDecision[];
  progress: { approved: number; of: number };
  target?: { minutes: number | null; due_at: string | null; state: "running" | "late" | "met" | "none" };
  late_minutes?: number | null;
  handed_over_at?: string | null;
};

/** A place on the way of a request, in the order it passes them. */
export type TRouteStop =
  | { kind: "submitted"; state: TStopState; at: string; by: TPerson | null }
  | TRouteStep
  | { kind: "work" | "done"; state: TStopState };

export type TReader = {
  label: string;
  /** How many people a team or a department stands for. */
  count: number | null;
  /** Of a person. */
  id?: string;
  /** Of an approver: the numbers of the steps. */
  steps?: number[];
  /** Whether one of the steps has begun. */
  begun?: boolean;
  /** For whom or what an approver is asked, once the request is sent. */
  as?: TStepAssignmentRole;
  /** Of emergency access. */
  until?: string;
};

export type TRequestReaders = {
  groups: {
    kind: "you" | "requester" | "sender" | "keepers" | "approvers" | "resolvers" | "managers" | "viewers" | "emergency";
    items: TReader[];
  }[];
  admins_can_read: boolean;
};

export type TRequestAnswer = {
  key: string;
  field_id: string;
  type: TForm["sections"][number]["questions"][number]["type"];
  label: string;
  value: TFieldValue;
  /** The answer as text where it names something: a choice, a box, a person, a department. Otherwise the value. */
  display: string;
  config?: TFieldConfig;
  /** Of a question for files. */
  files?: TFileValue[];
};

export type TRequestFile = TFileValue & {
  by: TPerson | null;
  at: string;
  /** Until then the reader may remove it, who added it. */
  removable_until: string | null;
};

/** What happened to a request, as the server tells it to everybody who may open it. */
export type TActivity = { id: string; at: string; by: TPerson | null } & (
  | { kind: "sent"; for?: TPerson | null }
  | {
      kind:
        | "sent_again"
        | "opened"
        | "resolved"
        | "closed"
        | "cancelled"
        | "reopened"
        | "unshared"
        | "task_linked"
        | "task_unlinked";
    }
  /** Without a reason before one was asked for. */
  | { kind: "shared"; reason?: string }
  | { kind: "step_started"; step: TActivityStep }
  | { kind: "handed_over"; step: TActivityStep; to: TPerson[] }
  | {
      kind: "decided";
      step: TActivityStep;
      for: TPerson | null;
      also_for?: TPerson[];
      decision: TDecision["decision"];
      comment: string;
    }
  /** Null stands for the title. */
  | { kind: "answers_changed"; questions: (TName | null)[] }
  | { kind: "taken" | "assigned" | "released"; who: TPerson | null }
  | { kind: "team"; team: TName | null }
  | { kind: "priority"; priority: string | null }
  | { kind: "status"; status?: TName }
  | { kind: "file_added"; file: TFileValue }
);
type TActivityStep = { number: number; name: TName };

/** A task of a project that the request led to. `task` is null for whoever may not open its project. */
export type TRequestTask = {
  id: string;
  task: {
    id: string;
    project_id: string;
    number: string;
    name: string;
    state: { name: string; name_ar: string; color: string; group: TStateGroups } | null;
    assignees: TPerson[];
  } | null;
};

/** A request that led to a task. `request` is null for whoever may not open it. */
export type TTaskRequest = { id: string; request: { id: string; number: string; name: string } | null };

export type TRequestRating = { score: number; comment: string; rated_at: string; editable_until: string };

export type TRequestDetail = Omit<TRequestRow, "pz"> & {
  description_html: string;
  pz: TRequestRow["pz"] & {
    answers: { section: string; items: TRequestAnswer[] }[];
    /** Only while the reader may change the answers. */
    form: TForm | null;
    /** With the form: the approval steps before the request is sent again. */
    steps?: TPortalStep[];
    /** Empty before it is sent. */
    route: TRouteStop[];
    readers: TRequestReaders;
    /** Those on the request itself. */
    files?: TRequestFile[];
    /** The tasks of projects that it led to, the oldest first. */
    tasks?: TRequestTask[];
    file_limits?: TFileLimits;
    actions: TRequestAction[];
    /** The numbers of the closed request that this one asks for again, and of those that ask for this one again. Only
     * those that the reader can open. */
    asked_before: string | null;
    asked_again: string[];
    /** Set when nothing but emergency access lets the reader see it. */
    emergency: { reason: string; expires_at: string } | null;
    /** An org admin asks to delete it for good. Only the managers of the department know that. */
    deletion: { by: TPerson | null; at: string; reason: string } | null;
    /** Only the requester and department managers see a saved rating. */
    rating?: TRequestRating | null;
    /** While the reader is asked to decide. */
    my_assignment: TMyAssignment | null;
    submitted_at: string | null;
    opened_at: string | null;
    resolved_at: string | null;
    closed_at: string | null;
    /** Whom the reader may give it to. */
    assignable: TPerson[];
    /** What the reader may set by hand now, the present status included. */
    statuses: { id: string; state_id: string; standard: TRequestStatus; label: string }[];
    type_version: number;
    /** Null when the requester sent it. */
    submitted_by: TPerson | null;
    /** Who answers for what an automation sent. Null for every other request. */
    looked_after_by: TPerson | null;
  };
};

/** Our tabs on "Your work" that a person has or has not. `count` is what waits for the person there. */
export type TWorkTab = { key: "requests" | "to-resolve" | "approvals" | "my_teams"; count: number | null };
