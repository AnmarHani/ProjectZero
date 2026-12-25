/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TDraggableData } from "@plane/constants";
import { STATE_GROUPS } from "@plane/constants";
import type { IState, IStateResponse } from "@plane/types";

export const orderStateGroups = (unorderedStateGroups: IStateResponse | undefined): IStateResponse | undefined => {
  if (!unorderedStateGroups) return undefined;
  // PROJECTZERO-PATCH(WS1) begin: Blocked in its place, and only where the project has such a state. Plane's states
  // address takes no new state of that group: the status sets make them.
  const ordered: IStateResponse = Object.assign(
    { backlog: [], unstarted: [], started: [], blocked: [], completed: [], cancelled: [] },
    unorderedStateGroups
  );
  if (!ordered.blocked?.length) delete ordered.blocked;
  return ordered;
  // PROJECTZERO-PATCH(WS1) end
};

export const sortStates = (states: IState[]) => {
  if (!states || states.length === 0) return;

  return states.toSorted((stateA, stateB) => {
    if (stateA.group === stateB.group) {
      return stateA.sequence - stateB.sequence;
    }
    return Object.keys(STATE_GROUPS).indexOf(stateA.group) - Object.keys(STATE_GROUPS).indexOf(stateB.group);
  });
};

// PROJECTZERO-PATCH(WS1) begin
/** Legacy projects can use the original five groups until one of their states is blocked. */
export const hasBlockedState = (states: readonly Pick<IState, "group">[] | undefined): boolean =>
  states?.some((state) => state.group === "blocked") ?? false;

export const visibleStateGroups = (includeBlocked: boolean) =>
  Object.values(STATE_GROUPS).filter(({ key }) => includeBlocked || key !== "blocked");
// PROJECTZERO-PATCH(WS1) end

export const getCurrentStateSequence = (
  groupSates: IState[],
  destinationData: TDraggableData,
  edge: string | undefined
) => {
  const defaultSequence = 65535;
  if (!edge) return defaultSequence;

  const currentStateIndex = groupSates.findIndex((state) => state.id === destinationData.id);
  const currentStateSequence = groupSates[currentStateIndex]?.sequence || undefined;

  if (!currentStateSequence) return defaultSequence;

  if (edge === "top") {
    const prevStateSequence = groupSates[currentStateIndex - 1]?.sequence || undefined;

    if (prevStateSequence === undefined) {
      return currentStateSequence - defaultSequence;
    }
    return (currentStateSequence + prevStateSequence) / 2;
  } else if (edge === "bottom") {
    const nextStateSequence = groupSates[currentStateIndex + 1]?.sequence || undefined;

    if (nextStateSequence === undefined) {
      return currentStateSequence + defaultSequence;
    }
    return (currentStateSequence + nextStateSequence) / 2;
  }
};
