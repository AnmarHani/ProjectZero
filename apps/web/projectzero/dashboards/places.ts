// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TDashboard, TDashboardRow } from "./types";

export type TDashboardsTab = "all" | "mine" | "shared" | "ready-made";
export type TLibraryView = "cards" | "list";

export const listParams = (tab: TDashboardsTab) => ({ tab: tab === "ready-made" ? "ready_made" : tab });

export function dashboardListHref(
  workspaceSlug: string,
  dashboard?: Pick<TDashboard, "project" | "ready_made" | "is_mine">
) {
  const home = `/${workspaceSlug}/dashboards/`;
  if (!dashboard || dashboard.project) return home;
  if (dashboard.ready_made) return home + "?tab=ready-made";
  return home + (dashboard.is_mine ? "?tab=mine" : "?tab=shared");
}

export const dashboardProjects = (row: TDashboardRow) => {
  const places = new Map((row.source_projects ?? []).map((p) => [p.id, p]));
  if (row.project) places.set(row.project.id, row.project);
  return [...places.values()];
};

type Section = { id: string; name: string; rows: TDashboardRow[] };

/** A repeated row points at the same report. This operation changes neither the audience nor its source filters. */
export function directorySections(rows: TDashboardRow[], project: string | null, group: boolean, locale: string) {
  const sections = new Map<string, Section>();
  const add = (id: string, name: string, row: TDashboardRow) => {
    const section = sections.get(id) ?? { id, name, rows: [] };
    section.rows.push(row);
    sections.set(id, section);
  };
  for (const row of rows) {
    const projects = dashboardProjects(row);
    if (project && !projects.some((p) => p.id === project)) continue;
    if (!group || project) add("all", "", row);
    else if (!projects.length) add("none", "", row);
    else for (const place of projects) add(place.id, place.label, row);
  }
  const ordered = [...sections.values()];
  ordered.sort((a, b) => Number(a.id === "none") - Number(b.id === "none") || a.name.localeCompare(b.name, locale));
  return ordered;
}

export type TLibrarySection = { id: "pinned" | "mine" | "shared" | "ready_made"; rows: TDashboardRow[] };

/** Each dashboard stands once: a pinned one on top, any other where it belongs. Reports of a project count as shared. */
export function librarySections(
  own: TDashboardRow[],
  readyMade: TDashboardRow[],
  tab: TDashboardsTab,
  project: string | null
): TLibrarySection[] {
  const here = project ? own.filter((row) => dashboardProjects(row).some(({ id }) => id === project)) : own;
  const isApart = tab === "all";
  const rest = (rows: TDashboardRow[]) => (isApart ? rows.filter((row) => !row.is_pinned) : rows);
  const mine = here.filter((row) => row.is_mine);
  const shared = here.filter((row) => !row.is_mine);
  const ready = project ? [] : readyMade;
  const sections: Record<TLibrarySection["id"], TDashboardRow[]> = {
    pinned: isApart ? [...here, ...ready].filter((row) => row.is_pinned) : [],
    mine: isApart || tab === "mine" ? rest(mine) : [],
    shared: isApart || tab === "shared" ? rest(shared) : [],
    ready_made: isApart || tab === "ready-made" ? rest(ready) : [],
  };
  return (Object.keys(sections) as TLibrarySection["id"][])
    .map((id) => ({ id, rows: sections[id] }))
    .filter(({ rows }) => rows.length);
}
