// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { EIssueFilterType } from "@plane/constants";
import { ProjectIssuesFilter } from "@/store/issue/project/filter.store";
import { WorkspaceIssuesFilter } from "@/store/issue/workspace/filter.store";
import type { IIssueRootStore } from "@/store/issue/root.store";
import type { TBaseIssue, IIssueFilters } from "@plane/types";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { installVisit, readListFilter } from "./find-visit";
import { reduce, WAITING } from "./ask";
import { findList, firstMatches } from "./find";

const project = "f12f5755-23f6-4ce3-8407-f3af68c0e37f";
const path = `/org/projects/${project}/issues/`;
const tree: TConditionTree = { and: [{ assignee_id__in: "@me" }, { target_date__relative: "before_today" }] };

test("the assistant keeps the accepted tree, unread words and address from the stream", () => {
  const data = { tree, open: null, unread: ["للفريق"] };
  const received = reduce(WAITING, { name: "filter", data });
  const ready = reduce(received, { name: "done", data: {} });
  assert.deepEqual(ready.filter, data);
  const refused = reduce(WAITING, { name: "error", data: { code: "not_a_filter", message: "" } });
  assert.equal(refused.status, "ready");
  assert.equal(refused.filter, null);
});

test("edited conditions replace the original query in the project link and list request together", () => {
  const list = findList("org", path + "?pz_filter=stale", tree);
  assert.equal(list?.project, project);
  assert.equal(list?.params.per_page, "10");
  assert.equal(list?.params.filters, JSON.stringify(tree));
  assert.equal(list?.href, path + "?pz_filter=" + encodeURIComponent(JSON.stringify(tree)));
});

test("outside a project, keep the personal restriction on the all-issues list", () => {
  const list = findList("org", null, tree);
  assert.equal(list?.project, undefined);
  assert.equal(list?.href, "/org/workspace-views/all-issues/?pz_filter=" + encodeURIComponent(JSON.stringify(tree)));
  assert.equal(findList("org", null, {})?.params.filters, "{}");
});

test("an unknown project link cannot silently broaden the search or reroute it elsewhere", () => {
  assert.equal(findList("other", path, tree), null);
  assert.equal(findList("org", "https://other.test" + path, tree), null);
  assert.equal(findList("org", "/org/projects/unknown/issues/", tree), null);
});

test("the preview uses the server count and caps the first rows at ten", () => {
  const results = Array.from({ length: 11 }, (_, i) => ({ id: String(i) }) as TBaseIssue);
  const found = firstMatches({ results, total_count: 42 });
  assert.equal(found.count, 42);
  assert.deepEqual(found.rows, results.slice(0, 10));
  assert.deepEqual(firstMatches({ results: [], total_count: 0 }), { rows: [], count: 0 });
  assert.throws(() => firstMatches({ results: {}, total_count: 0 }));
});

test("only recognized filter trees open a temporary list, including an explicitly cleared answer", () => {
  assert.deepEqual(readListFilter(JSON.stringify(tree)), tree);
  assert.deepEqual(readListFilter("{}"), {});
  for (const bad of [
    null,
    "null",
    "no",
    "[]",
    '{"and":[]}',
    '{"unknown__in":"1"}',
    '{"state_id__in":{"hidden":"test"}}',
  ]) {
    assert.equal(readListFilter(bad), undefined);
  }
});

const settings = (priority: string): IIssueFilters => ({
  richFilters: { priority__in: priority },
  displayFilters: { sub_issue: true },
  displayProperties: undefined,
  kanbanFilters: undefined,
});

test("reset restores the original filter and display after temporary edits, leaving other lists untouched", () => {
  const original = settings("urgent");
  const other = settings("low");
  const filters: Record<string, IIssueFilters> = { project: original, other };
  const reset = installVisit(filters, "project", settings("high"));
  filters.project.richFilters = {};
  filters.project.displayFilters = { sub_issue: false };
  reset();
  assert.equal(filters.project, original);
  assert.deepEqual(original, settings("urgent"));
  assert.equal(filters.other, other);
});

test("leaving a temporary list does not overwrite replacement settings or leave a new entry", () => {
  const filters: Record<string, IIssueFilters> = {};
  const reset = installVisit(filters, "project", settings("high"));
  reset();
  assert.deepEqual(filters, {});
  const close = installVisit(filters, "project", settings("high"));
  filters.project = settings("urgent");
  close();
  assert.deepEqual(filters.project, settings("urgent"));
});

test("project settings arriving after a linked visit wait for reset and temporary display choices are never saved", async () => {
  const store = new ProjectIssuesFilter({} as IIssueRootStore);
  store.projectService.getProjectUserProperties = async () =>
    ({ rich_filters: { priority__in: "urgent" } }) as Awaited<
      ReturnType<typeof store.projectService.getProjectUserProperties>
    >;
  store.projectService.updateProjectUserProperties = async () => assert.fail("temporary settings persisted");
  const pending = store.fetchFilters("org", project);
  const reset = installVisit(store.filters, project, settings("high"));
  await pending;
  assert.deepEqual(store.filters[project].richFilters, settings("high").richFilters);
  await store.updateFilters("org", project, EIssueFilterType.DISPLAY_PROPERTIES, { priority: true });
  reset();
  assert.deepEqual(store.filters[project].richFilters, settings("urgent").richFilters);
});

test("a linked workspace list keeps its display changes out of shared browser storage", async () => {
  const store = new WorkspaceIssuesFilter({} as IIssueRootStore);
  store.handleIssuesLocalFilters.set = () => assert.fail("temporary settings persisted");
  const reset = installVisit(store.filters, "all-issues", settings("high"));
  await store.updateFilters("org", undefined, EIssueFilterType.DISPLAY_PROPERTIES, { priority: true }, "all-issues");
  assert.equal(store.filters["all-issues"].displayProperties?.priority, true);
  reset();
  assert.equal(store.filters["all-issues"], undefined);
});

test("account changes discard the previous person's settings on leaving the linked list", () => {
  const filters = { project: settings("urgent") };
  const reset = installVisit(filters, "project", settings("high"));
  reset(false);
  assert.equal(filters.project, undefined);
});
