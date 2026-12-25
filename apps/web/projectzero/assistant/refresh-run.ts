// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { mutate } from "swr";
import type { CoreRootStore } from "@/store/root.store";
import type { TResult } from "./ask";
import { kindOf, placeOf } from "./confirm";
import type { TRow } from "./confirm";

/** Use the corrected destination, including when a personal task was turned into a work item or vice versa. */
export function affectedLists(results: TResult[], rows: TRow[]) {
  const projects = new Set<string>();
  let personal = false;
  for (const result of results) {
    if (result.state !== "done") continue;
    const row = rows.find((r) => r.action.n === result.n);
    const kind = row ? kindOf(row) : "";
    if (result.thing?.kind === "personal" || kind.startsWith("personal.")) personal = true;
    const project = row && (placeOf(row) ?? row.action.readers?.project_id);
    if (project && (result.thing?.kind === "item" || kind.startsWith("item."))) projects.add(project);
  }
  return { personal, projects };
}

/** The item a person actually has open, whether in the side panel, project or short link. */
export function openItem({ router, issue }: CoreRootStore) {
  const code = router.query?.workItem?.toString();
  const details = issue.issueDetail;
  return (
    details?.peekIssue?.issueId ??
    router.issueId ??
    (code ? details.issue.getIssueIdByIdentifier(code) : undefined) ??
    null
  );
}

/** A project list store holds the visible project only. Refreshing a different one would replace its rows. */
export function refreshRun(root: CoreRootStore, person: string, results: TResult[], rows: TRow[]) {
  if (root.user.data?.id !== person) return;
  const { personal, projects } = affectedLists(results, rows);
  const jobs: Promise<unknown>[] = [];
  if (personal) jobs.push(mutate(["pz-personal-tasks", person]));
  const { issue, router, projectRoot } = root;
  const { workspaceSlug: slug, projectId, cycleId, moduleId, viewId, globalViewId, userId } = router;
  if (slug && projects.size) {
    const visible = openItem(root);
    if (visible) {
      const committed = rows.filter(
        ({ action }) =>
          action.thing?.id === visible && results.some(({ n, state }) => n === action.n && state === "done")
      );
      const project = committed[0] && placeOf(committed[0]);
      if (project && committed.some(({ action }) => action.kind === "item.comment"))
        jobs.push(issue.issueDetail.comment.fetchComments(slug, project, visible, "mutate"));
      if (project && committed.some(({ action }) => action.kind === "item.change"))
        jobs.push(issue.issueDetail.issue.fetchIssue(slug, project, visible));
    }
    for (const id of projects) jobs.push(projectRoot.project.fetchProjectDetails(slug, id));
    if (globalViewId)
      jobs.push(issue.workspaceIssues.fetchIssuesWithExistingPagination(slug, globalViewId, "mutation"));
    if (userId && router.profileViewId)
      jobs.push(issue.profileIssues.fetchIssuesWithExistingPagination(slug, userId, "mutation"));
    if (projectId && projects.has(projectId)) {
      if (cycleId) jobs.push(issue.cycleIssues.fetchIssuesWithExistingPagination(slug, projectId, "mutation", cycleId));
      else if (moduleId)
        jobs.push(issue.moduleIssues.fetchIssuesWithExistingPagination(slug, projectId, "mutation", moduleId));
      else if (viewId)
        jobs.push(issue.projectViewIssues.fetchIssuesWithExistingPagination(slug, projectId, viewId, "mutation"));
      else jobs.push(issue.projectIssues.fetchIssuesWithExistingPagination(slug, projectId, "mutation"));
    }
  }
  // The server has already committed. A failed list refresh must never prompt another Confirm.
  void Promise.allSettled(jobs);
}
