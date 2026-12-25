// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { ISSUE_DISPLAY_FILTERS_BY_PAGE, PENDING_STATE_GROUPS, STATE_GROUPS } from "@plane/constants";
import type { IState, IStateResponse, TIssue } from "@plane/types";
import { getDistributionPathsPostUpdate } from "../distribution-update";
import { hasBlockedState, orderStateGroups, sortStates, visibleStateGroups } from "../work-item/state";

const state = (id: string, group: IState["group"], sequence = 1) => ({ id, group, sequence }) as IState;

test("Blocked is the sixth group, between In progress and Done, and is unfinished", () => {
  assert.deepEqual(Object.keys(STATE_GROUPS), ["backlog", "unstarted", "started", "blocked", "completed", "cancelled"]);
  assert.ok(PENDING_STATE_GROUPS.includes("blocked"));
  assert.deepEqual(
    visibleStateGroups(true).map(({ label }) => label),
    ["Backlog", "Todo", "In progress", "Blocked", "Done", "Cancelled"]
  );
});

test("a project's states come in the order of the groups", () => {
  const states = [state("done", "completed"), state("waiting", "blocked"), state("doing", "started")];
  assert.deepEqual(
    sortStates(states)?.map(({ id }) => id),
    ["doing", "waiting", "done"]
  );
});

test("the group Blocked shows where a project has such a state, and only there", () => {
  const withBlocked = { completed: [state("done", "completed")], blocked: [state("waiting", "blocked")] };
  const shown = (groups: object) => Object.keys(orderStateGroups(groups as IStateResponse) ?? {});
  assert.deepEqual(shown(withBlocked), ["backlog", "unstarted", "started", "blocked", "completed", "cancelled"]);
  const without = { started: [state("doing", "started")] };
  assert.deepEqual(shown(without), ["backlog", "unstarted", "started", "completed", "cancelled"]);
  assert.equal(hasBlockedState(undefined), false);
  assert.deepEqual(
    visibleStateGroups(hasBlockedState(without.started)).map(({ key }) => key),
    shown(without)
  );
  assert.deepEqual(
    visibleStateGroups(hasBlockedState(withBlocked.blocked)).map(({ key }) => key),
    shown(withBlocked)
  );
});

test("a move to Blocked updates Plane's In progress cycle and module totals", () => {
  const item = (state_id: string) => ({ state_id, assignee_ids: [], label_ids: [] }) as unknown as TIssue;
  const states = { done: state("done", "completed"), blocked: state("blocked", "blocked") };
  const { pathUpdates } = getDistributionPathsPostUpdate(item("done"), item("blocked"), states);
  assert.ok(pathUpdates.some(({ path, value }) => path[0] === "completed_issues" && value === -1));
  assert.ok(pathUpdates.some(({ path, value }) => path[0] === "started_issues" && value === 1));
  assert.ok(pathUpdates.some(({ path }) => path[0] === "started_estimate_points"));
  assert.ok(pathUpdates.every(({ path }) => !path[0].startsWith("blocked")));
});

test("project lists and boards offer grouping by state group", () => {
  const { list, kanban } = ISSUE_DISPLAY_FILTERS_BY_PAGE.issues.layoutOptions;
  assert.ok(list?.display_filters.group_by?.includes("state_detail.group"));
  assert.ok(kanban?.display_filters.group_by?.includes("state_detail.group"));
});
