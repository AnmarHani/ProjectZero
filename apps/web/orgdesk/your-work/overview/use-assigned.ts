// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "react-router";
import useSWR from "swr";
import { COMPLETED_STATE_GROUPS, STATE_GROUPS } from "@plane/constants";
import type { TIssue } from "@plane/types";
import { useIssues } from "@/hooks/store/use-issues";
import { useUser } from "@/hooks/store/user";
import { store } from "@/lib/store-context";
import { UserService } from "@/services/user.service";

const userService = new UserService();

const CLOSED = new Set([...COMPLETED_STATE_GROUPS, STATE_GROUPS.cancelled.key]);
export const OPEN_STATE_GROUPS = Object.values(STATE_GROUPS)
  .map(({ key }) => key)
  .filter((key) => !CLOSED.has(key));

/** The open work items of the signed-in person, the nearest due date first. They go into Plane's own store, so a change
 * made on any screen shows here. To be used in an observer. */
export function useAssigned() {
  const { workspaceSlug } = useParams();
  const { data: currentUser } = useUser();
  const { issueMap } = useIssues();
  const { data, isLoading, mutate } = useSWR(
    currentUser && workspaceSlug ? ["od-assigned", currentUser.id, workspaceSlug] : null,
    async ([, userId, slug]) => {
      const { results, total_count } = await userService.getUserProfileIssues(slug, userId, {
        assignees: userId,
        state_group: OPEN_STATE_GROUPS.join(","),
        order_by: "target_date",
        per_page: 100,
        cursor: "100:0:0",
      });
      // Without a grouping the answer is a plain list.
      const issues = results as TIssue[];
      store.issue.issues.addIssue(issues);
      return { ids: issues.map(({ id }) => id), total: total_count };
    }
  );
  return {
    issues: data?.ids.flatMap((id) => issueMap[id] ?? []),
    total: data?.total ?? 0,
    hasFailed: !data && !isLoading,
    retry: () => mutate(),
  };
}
