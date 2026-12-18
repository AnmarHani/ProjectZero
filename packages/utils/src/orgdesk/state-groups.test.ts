// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { PENDING_STATE_GROUPS, STATE_GROUPS } from "@plane/constants";
import type { IState, IStateResponse } from "@plane/types";
import { orderStateGroups, sortStates } from "../work-item/state";

const state = (id: string, group: IState["group"], sequence = 1) => ({ id, group, sequence }) as IState;

test("Blocked is the sixth group, between In progress and Done, and is unfinished", () => {
  assert.deepEqual(Object.keys(STATE_GROUPS), ["backlog", "unstarted", "started", "blocked", "completed", "cancelled"]);
  assert.ok(PENDING_STATE_GROUPS.includes("blocked"));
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
});
