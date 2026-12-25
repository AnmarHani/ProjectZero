// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { EIssueFilterType } from "@plane/constants";
import { EIssueLayoutTypes } from "@plane/types";
import type { IIssueRootStore } from "../../store/issue/root.store";
import { WorkspaceIssuesFilter } from "../../store/issue/workspace/filter.store";
import { ProfileIssuesFilter } from "../../store/issue/profile/filter.store";
import { profileScope, scopedPage, workDisplay } from "./settings";

test("a cross-project board always has a usable grouping, including saved project settings", () => {
  const board = EIssueLayoutTypes.KANBAN;
  assert.equal(workDisplay({ layout: board, group_by: null }, board).group_by, "priority");
  const settings = workDisplay({ layout: board, group_by: "state", sub_group_by: "state_detail.group" }, board);
  assert.equal(settings.group_by, "state_detail.group");
  assert.equal(settings.sub_group_by, null);
  assert.equal(workDisplay({ layout: "unknown" }, EIssueLayoutTypes.LIST).layout, EIssueLayoutTypes.LIST);
});

test("only the reader's own Assigned calendar replaces meetings with the separate appointment feed", () => {
  assert.deepEqual(profileScope("assigned", "self", "self", true), { assignees: "self", exclude_meetings: "1" });
  assert.deepEqual(profileScope("assigned", "other", "self", true), { assignees: "other" });
  assert.deepEqual(profileScope("assigned", "self", "self", false), { assignees: "self" });
  assert.deepEqual(profileScope("created", "self", "self", true), { created_by: "self" });
  assert.deepEqual(profileScope("subscribed", "self", "self", true), { subscriber: "self" });
});

for (const scope of ["workspace", "profile"] as const) {
  test(scope + " queries use the active layout, date range and group cursor", async () => {
    const issues = { clear() {}, fetchIssuesWithExistingPagination() {} };
    const root = {
      profileIssues: issues,
      workspaceIssues: issues,
      currentUserId: "reader",
      globalViewId: "all-issues",
      userId: "person",
    } as unknown as IIssueRootStore;
    const id = scope === "workspace" ? "all-issues" : "person";
    const store = scope === "workspace" ? new WorkspaceIssuesFilter(root) : new ProfileIssuesFilter(root);
    store.handleIssuesLocalFilters.fetchFiltersFromStorage = () => [];
    store.handleIssuesLocalFilters.set = () => {};
    if (store instanceof WorkspaceIssuesFilter) await store.fetchFilters("org", "all-issues");
    else await store.fetchFilters("org", id);
    for (const layout of Object.values(EIssueLayoutTypes)) {
      // oxlint-disable-next-line no-await-in-loop -- Each change uses the previous layout in this store.
      await store.updateFilters(
        "org",
        undefined,
        EIssueFilterType.DISPLAY_FILTERS,
        { layout, group_by: "priority", sub_group_by: "project" },
        id
      );
      const grouped = layout === "list" || layout === "kanban";
      const options = { canGroup: grouped, perPageCount: 20 };
      const params = store.getFilterParams(options, id, undefined, undefined, undefined);
      assert.equal(params.layout, layout);
      assert.equal(params.group_by, grouped ? "priority" : undefined);
      assert.equal(params.sub_group_by, grouped ? "project_id" : undefined);
      assert.equal(params.expand, undefined);
      if (grouped) {
        const page = store.getFilterParams(options, id, "20:1:0", "high", "project-1");
        assert.equal(page.cursor, "20:1:0");
        assert.equal(page.priority, "high");
        assert.equal(page.project, "project-1");
        assert.equal(page.group_by, undefined);
      }
      if (layout === "calendar") {
        const page = store.getFilterParams(
          { ...options, canGroup: true, groupedBy: "target_date", after: "2026-01-01", before: "2026-01-31" },
          id,
          undefined,
          undefined,
          undefined
        );
        assert.equal(page.group_by, "target_date");
        assert.equal(page.target_date, "2026-01-01;after,2026-01-31;before");
      }
    }
  });
}

test("requesting another member's group cannot replace the assigned tab's scope", () => {
  const page = scopedPage(
    { assignees: "co-assignee", filters: JSON.stringify({ priority__in: "high" }) },
    profileScope("assigned", "reader", "reader", false)
  );
  assert.equal(page.assignees, "reader");
  assert.deepEqual(JSON.parse(String(page.filters)), {
    and: [{ priority__in: "high" }, { assignee_id__in: "co-assignee" }],
  });
});
