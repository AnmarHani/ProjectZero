// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

export const DIRECTORY_TABS = ["all", "mine", "shared", "favorites"] as const;
export const MAX_SEARCH_LENGTH = 500;
export type TDirectoryTab = (typeof DIRECTORY_TABS)[number];
export type TDirectoryQuery = { tab: TDirectoryTab; project: string | null; q: string; page: number };

export function readDirectoryQuery(params: URLSearchParams): TDirectoryQuery {
  const page = Number(params.get("page"));
  return {
    tab: DIRECTORY_TABS.find((tab) => tab === params.get("tab")) ?? "all",
    project: params.get("project") || null,
    q: (params.get("q") ?? "").slice(0, MAX_SEARCH_LENGTH),
    page: Number.isInteger(page) && page > 0 && page <= 1_000_000_000 ? page : 1,
  };
}

/** Keep every filter when changing pages. A new filter always starts at the first result. */
export function changeDirectoryQuery(query: TDirectoryQuery, change: Partial<TDirectoryQuery>) {
  const { tab, project, q } = { ...query, ...change };
  const params = new URLSearchParams();
  if (tab !== "all") params.set("tab", tab);
  if (project) params.set("project", project);
  if (q) params.set("q", q);
  if (change.page && change.page > 1) params.set("page", String(change.page));
  return params;
}
