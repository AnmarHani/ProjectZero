/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import type { IProjectView, IWorkspaceView } from "@plane/types";
import { EIssueLayoutTypes } from "@plane/types";
import { GlobalViewStore } from "../../../store/global-view.store";
import type { IIssueRootStore } from "../../../store/issue/root.store";
import { WorkspaceIssuesFilter } from "../../../store/issue/workspace/filter.store";
import { ProjectViewStore } from "../../../store/project-view.store";
import type { CoreRootStore } from "../../../store/root.store";

import { loadViewItems } from "./access";

test("workspace views with a project layout still render their items without changing the saved layout", async () => {
  const saved = { display_filters: { layout: EIssueLayoutTypes.LIST, order_by: "priority" }, rich_filters: {} };
  const root = {
    rootStore: { globalView: { fetchGlobalViewDetails: async () => saved } },
  } as unknown as IIssueRootStore;
  const store = new WorkspaceIssuesFilter(root);
  store.handleIssuesLocalFilters.fetchFiltersFromStorage = () => [];
  const viewId = "custom" as Parameters<typeof store.fetchFilters>[1];
  await store.fetchFilters("org", viewId);
  assert.equal(store.filters[viewId].displayFilters?.layout, EIssueLayoutTypes.LIST);
  assert.equal(store.filters[viewId].displayFilters?.order_by, "priority");
  assert.equal(saved.display_filters.layout, EIssueLayoutTypes.LIST);
});

function fixture(scope: "project" | "workspace") {
  const filters: Record<string, unknown> = { current: { name: "private" }, other: {} };
  const issues = {
    calls: 0,
    clear() {
      this.calls++;
    },
  };
  const root = {
    router: { viewId: "current", globalViewId: "current" },
    workspaceRoot: { currentWorkspace: { slug: "org", id: "here" } },
    issue: {
      projectViewIssuesFilter: { filters },
      workspaceIssuesFilter: { filters },
      projectViewIssues: issues,
      workspaceIssues: issues,
    },
  } as unknown as CoreRootStore;
  const current = { id: "current", name: "Marked", project: "here", workspace: "here" } as IProjectView &
    IWorkspaceView;
  const other = { ...current, id: "other", project: "elsewhere", workspace: "elsewhere" };
  const store = scope === "project" ? new ProjectViewStore(root) : new GlobalViewStore(root);
  const rows = store instanceof ProjectViewStore ? store.viewMap : store.globalViewMap;
  rows.current = current;
  rows.other = other;
  const detail = (status: number) => {
    const reject = async () => {
      throw { response: { status } };
    };
    if (store instanceof ProjectViewStore) {
      store.viewService.getViewDetails = reject;
      return store.fetchViewDetails("org", "here", "current");
    }
    store.workspaceService.getViewDetails = reject;
    return store.fetchGlobalViewDetails("org", "current");
  };
  const refresh = () => {
    if (store instanceof ProjectViewStore) {
      store.viewService.getViews = async () => [];
      return store.fetchViews("org", "here");
    }
    store.workspaceService.getAllViews = async () => [];
    return store.fetchAllGlobalViews("org");
  };
  return { detail, refresh, filters, issues, rows, root };
}

for (const scope of ["project", "workspace"] as const) {
  for (const status of [403, 404]) {
    test(`${scope}: a ${status} clears the title, filters and active items`, async () => {
      const { detail, filters, issues, rows } = fixture(scope);
      await assert.rejects(detail(status));
      assert.deepEqual(Object.keys(rows), ["other"]);
      assert.deepEqual(Object.keys(filters), ["other"]);
      assert.equal(issues.calls, 1);
    });
  }
  test(`${scope}: an outage is not a revocation`, async () => {
    const { detail, filters, issues, rows } = fixture(scope);
    await assert.rejects(detail(503));
    assert.ok(rows.current);
    assert.ok(filters.current);
    assert.equal(issues.calls, 0);
  });
  test(`${scope}: a fresh list removes absent views in that scope only`, async () => {
    const { refresh, filters, rows, issues, root } = fixture(scope);
    Object.assign(root.router, { viewId: "other", globalViewId: "other" });
    await refresh();
    assert.deepEqual(Object.keys(rows), ["other"]);
    assert.deepEqual(Object.keys(filters), ["other"]);
    assert.equal(issues.calls, 0);
  });
}

test("A rejected view stops loading and never fetches unfiltered items", async () => {
  const loading: boolean[] = [];
  const failure = new Error("closed");
  await assert.rejects(
    loadViewItems(
      (value) => loading.push(value),
      async () => {
        throw failure;
      },
      async () => assert.fail("item query ran")
    ),
    failure
  );
  assert.deepEqual(loading, [true, false]);
});

test("The loader also settles after a work-item error", async () => {
  const loading: boolean[] = [];
  const failure = new Error("offline");
  await assert.rejects(
    loadViewItems(
      (value) => loading.push(value),
      async () => {},
      async () => {
        throw failure;
      }
    ),
    failure
  );
  assert.deepEqual(loading, [true, false]);
});
