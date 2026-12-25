// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type {
  IIssueDisplayFilterOptions,
  IIssueFilters,
  ILayoutDisplayFiltersOptions,
  IProjectView,
  TWorkItemFilterExpression,
} from "@plane/types";

export const choices = ["layout", "filters", "project", "grouping", "ordering", "properties"] as const;
type Choice = (typeof choices)[number];
type Display = IIssueDisplayFilterOptions & { pz_controls?: Choice[] };
type Saved = Pick<IProjectView, "display_filters">;

/** A null view is a built-in tab. Old saved views default to their saved choices. */
export function allowedControls(view?: Saved | null) {
  if (!view) return new Set<Choice>(choices);
  const selected = (view.display_filters as Display | undefined)?.pz_controls;
  return new Set(choices.filter((key) => Array.isArray(selected) && selected.includes(key)));
}

export function displayOptions(
  options: ILayoutDisplayFiltersOptions | undefined,
  allowed: ReadonlySet<Choice>
): ILayoutDisplayFiltersOptions | undefined {
  if (!options) return;
  const display_filters = { ...options.display_filters };
  if (!allowed.has("grouping")) {
    delete display_filters.group_by;
    delete display_filters.sub_group_by;
  }
  if (!allowed.has("ordering")) delete display_filters.order_by;
  const properties = allowed.has("properties");
  const visible = {
    display_filters,
    display_properties: properties ? options.display_properties : [],
    extra_options: properties ? options.extra_options : { access: false, values: [] },
  };
  return display_filters.group_by?.length ||
    display_filters.order_by?.length ||
    visible.display_properties.length ||
    visible.extra_options.access
    ? visible
    : undefined;
}

export function copySettings(
  view: Pick<IProjectView, "display_filters" | "display_properties" | "rich_filters">,
  live?: IIssueFilters,
  project?: string
) {
  // No identity, sharing, hidden filters or public link follows a private copy.
  const display: Display = { ...(live?.displayFilters ?? view.display_filters), pz_controls: [] };
  return {
    display_filters: display,
    display_properties: live?.displayProperties ?? view.display_properties,
    rich_filters: narrowProject(live?.richFilters ?? view.rich_filters ?? {}, project ?? null),
  };
}

/** Selecting a project can narrow the saved results but cannot replace a saved condition. */
export function narrowProject(base: TWorkItemFilterExpression, project: string | null): TWorkItemFilterExpression {
  if (!project) return base;
  const narrowed = { project_id__in: project };
  return (Object.keys(base).length ? { and: [base, narrowed] } : narrowed) as TWorkItemFilterExpression;
}
