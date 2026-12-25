/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TStateGroups } from "@plane/types";

export type TDraggableData = {
  groupKey: TStateGroups;
  id: string;
};

export const BLOCKED_STATE_COLOR = "#C65D21"; // PROJECTZERO-PATCH(WS1)

// Plane's existing cycle and module analytics count Blocked as In progress.
const STARTED_STATE_DISTRIBUTION = {
  key: "started",
  issues: "started_issues",
  points: "started_estimate_points",
} as const; // PROJECTZERO-PATCH(WS1)

export const STATE_GROUPS: {
  [key in TStateGroups]: {
    key: TStateGroups;
    label: string;
    defaultStateName: string;
    color: string;
  };
} = {
  backlog: {
    key: "backlog",
    label: "Backlog",
    defaultStateName: "Backlog",
    color: "#d9d9d9",
  },
  unstarted: {
    key: "unstarted",
    label: "Todo", // PROJECTZERO-PATCH(WS1)
    defaultStateName: "Todo",
    color: "#3f76ff",
  },
  started: {
    key: "started",
    label: "In progress", // PROJECTZERO-PATCH(WS1)
    defaultStateName: "In Progress",
    color: "#f59e0b",
  },
  // PROJECTZERO-PATCH(WS1) begin
  blocked: {
    key: "blocked",
    label: "Blocked",
    defaultStateName: "Blocked",
    color: BLOCKED_STATE_COLOR,
  },
  // PROJECTZERO-PATCH(WS1) end
  completed: {
    key: "completed",
    label: "Done", // PROJECTZERO-PATCH(WS1)
    defaultStateName: "Done",
    color: "#16a34a",
  },
  cancelled: {
    key: "cancelled",
    label: "Cancelled", // PROJECTZERO-PATCH(WS1)
    defaultStateName: "Cancelled",
    color: "#dc2626",
  },
};

export const ARCHIVABLE_STATE_GROUPS = [STATE_GROUPS.completed.key, STATE_GROUPS.cancelled.key];
export const COMPLETED_STATE_GROUPS = [STATE_GROUPS.completed.key];
export const PENDING_STATE_GROUPS = [
  STATE_GROUPS.backlog.key,
  STATE_GROUPS.unstarted.key,
  STATE_GROUPS.started.key,
  STATE_GROUPS.blocked.key, // PROJECTZERO-PATCH(WS1)
  STATE_GROUPS.cancelled.key,
];

export const STATE_DISTRIBUTION = {
  [STATE_GROUPS.backlog.key]: {
    key: STATE_GROUPS.backlog.key,
    issues: "backlog_issues",
    points: "backlog_estimate_points",
  },
  [STATE_GROUPS.unstarted.key]: {
    key: STATE_GROUPS.unstarted.key,
    issues: "unstarted_issues",
    points: "unstarted_estimate_points",
  },
  // PROJECTZERO-PATCH(WS1) begin
  started: STARTED_STATE_DISTRIBUTION,
  blocked: STARTED_STATE_DISTRIBUTION,
  // PROJECTZERO-PATCH(WS1) end
  [STATE_GROUPS.completed.key]: {
    key: STATE_GROUPS.completed.key,
    issues: "completed_issues",
    points: "completed_estimate_points",
  },
  [STATE_GROUPS.cancelled.key]: {
    key: STATE_GROUPS.cancelled.key,
    issues: "cancelled_issues",
    points: "cancelled_estimate_points",
  },
};

export const PROGRESS_STATE_GROUPS_DETAILS = [
  {
    key: "completed_issues",
    title: "Completed",
    color: "#16A34A",
  },
  {
    key: "started_issues",
    title: "Started",
    color: "#F59E0B",
  },
  {
    key: "unstarted_issues",
    title: "Unstarted",
    color: "#3A3A3A",
  },
  {
    key: "backlog_issues",
    title: "Backlog",
    color: "#A3A3A3",
  },
];

export const DISPLAY_WORKFLOW_PRO_CTA = false;
