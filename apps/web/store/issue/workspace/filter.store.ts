/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { isEmpty, set } from "lodash-es";
import { action, computed, makeObservable, observable, runInAction } from "mobx";
import { computedFn } from "mobx-utils";
// plane imports
import type { TSupportedFilterTypeForUpdate } from "@plane/constants";
import { EIssueFilterType } from "@plane/constants";
import type {
  IIssueDisplayFilterOptions,
  IIssueDisplayProperties,
  TIssueKanbanFilters,
  IIssueFilters,
  TIssueParams,
  TStaticViewTypes,
  IssuePaginationOptions,
  TWorkItemFilterExpression,
  TSupportedFilterForUpdate,
} from "@plane/types";
import { EIssuesStoreType, EIssueLayoutTypes, STATIC_VIEW_TYPES } from "@plane/types";
import { scopedPage, workDisplay } from "@/projectzero/work-surfaces/settings"; // PROJECTZERO-PATCH(W38)
import { handleIssueQueryParamsByLayout } from "@plane/utils";
import { isFindVisit } from "@/projectzero/assistant/find-visit"; // PROJECTZERO-PATCH(W34)
import { narrowProject } from "@/projectzero/components/views/controls"; // PROJECTZERO-PATCH(W42)
// local imports
import type { IBaseIssueFilterStore, IIssueFilterHelperStore } from "../helpers/issue-filter-helper.store";
import { IssueFilterHelperStore } from "../helpers/issue-filter-helper.store";
import type { IIssueRootStore } from "../root.store";

type TWorkspaceFilters = TStaticViewTypes;

export type TBaseFilterStore = IBaseIssueFilterStore & IIssueFilterHelperStore;

export interface IWorkspaceIssuesFilter extends TBaseFilterStore {
  // PROJECTZERO-PATCH(W42) begin
  selectedProject: Record<string, string | undefined>;
  selectProject: (workspaceSlug: string, viewId: string, project: string | null) => void;
  // PROJECTZERO-PATCH(W42) end
  // fetch action
  fetchFilters: (workspaceSlug: string, viewId: string) => Promise<void>;
  updateFilterExpression: (workspaceSlug: string, viewId: string, filters: TWorkItemFilterExpression) => Promise<void>;
  updateFilters: (
    workspaceSlug: string,
    projectId: string | undefined,
    filterType: TSupportedFilterTypeForUpdate,
    filters: TSupportedFilterForUpdate,
    viewId: string
  ) => Promise<void>;
  //helper action
  getIssueFilters: (viewId: string | undefined) => IIssueFilters | undefined;
  getAppliedFilters: (viewId: string) => Partial<Record<TIssueParams, string | boolean>> | undefined;
  getFilterParams: (
    options: IssuePaginationOptions,
    viewId: string,
    cursor: string | undefined,
    groupId: string | undefined,
    subGroupId: string | undefined
  ) => Partial<Record<TIssueParams, string | boolean>>;
}

export class WorkspaceIssuesFilter extends IssueFilterHelperStore implements IWorkspaceIssuesFilter {
  // observables
  filters: { [viewId: string]: IIssueFilters } = {};
  selectedProject: Record<string, string | undefined> = {}; // PROJECTZERO-PATCH(W42)
  // root store
  rootIssueStore;

  constructor(_rootStore: IIssueRootStore) {
    super();
    makeObservable(this, {
      // observables
      filters: observable,
      selectedProject: observable, // PROJECTZERO-PATCH(W42)
      // computed
      issueFilters: computed,
      appliedFilters: computed,
      // fetch actions
      fetchFilters: action,
      updateFilters: action,
    });
    // root store
    this.rootIssueStore = _rootStore;
  }

  getIssueFilters = (viewId: string | undefined) => {
    if (!viewId) return undefined;

    const displayFilters = this.filters[viewId] || undefined;
    if (isEmpty(displayFilters)) return undefined;

    const _filters: IIssueFilters = this.computedIssueFilters(displayFilters);

    return _filters;
  };

  getAppliedFilters = (viewId: string | undefined) => {
    if (!viewId) return undefined;

    const userFilters = this.getIssueFilters(viewId);
    if (!userFilters) return undefined;

    const filteredParams = handleIssueQueryParamsByLayout(userFilters.displayFilters?.layout, "my_issues"); // PROJECTZERO-PATCH(W38)
    if (!filteredParams) return undefined;

    const filteredRouteParams: Partial<Record<TIssueParams, string | boolean>> = this.computedFilteredParams(
      narrowProject(userFilters.richFilters ?? {}, this.selectedProject[viewId] ?? null), // PROJECTZERO-PATCH(W42)
      userFilters?.displayFilters,
      filteredParams
    );

    delete filteredRouteParams.expand; // PROJECTZERO-PATCH(W38): dependency expansion is project-only.
    return filteredRouteParams;
  };

  get issueFilters() {
    const viewId = this.rootIssueStore.globalViewId;
    return this.getIssueFilters(viewId);
  }

  get appliedFilters() {
    const viewId = this.rootIssueStore.globalViewId;
    return this.getAppliedFilters(viewId);
  }

  getFilterParams = computedFn(
    (
      options: IssuePaginationOptions,
      viewId: string,
      cursor: string | undefined,
      groupId: string | undefined,
      subGroupId: string | undefined
    ) => {
      // PROJECTZERO-PATCH(W38) begin
      const page = this.getPaginationParams(this.getAppliedFilters(viewId), options, cursor, groupId, subGroupId);
      const scope = STATIC_VIEW_TYPES.includes(viewId)
        ? this.getFilterConditionBasedOnViews(this.rootIssueStore.currentUserId, viewId)
        : undefined;
      return scopedPage(page, scope);
      // PROJECTZERO-PATCH(W38) end
    }
  );

  fetchFilters = async (workspaceSlug: string, viewId: TWorkspaceFilters) => {
    if (isFindVisit(this.filters[viewId])) return; // PROJECTZERO-PATCH(W34)
    let richFilters: TWorkItemFilterExpression;
    let displayFilters: IIssueDisplayFilterOptions;
    let displayProperties: IIssueDisplayProperties;
    let kanbanFilters: TIssueKanbanFilters = {
      group_by: [],
      sub_group_by: [],
    };

    const _filters = this.handleIssuesLocalFilters.get(
      // PROJECTZERO-PATCH(W38)
      EIssuesStoreType.GLOBAL,
      workspaceSlug,
      viewId,
      this.rootIssueStore.currentUserId
    );
    displayFilters = this.computedDisplayFilters(_filters?.display_filters, {
      layout: EIssueLayoutTypes.SPREADSHEET,
      order_by: "-created_at",
    });
    displayProperties = this.computedDisplayProperties(_filters?.display_properties);
    kanbanFilters = {
      group_by: _filters?.kanban_filters?.group_by || [],
      sub_group_by: _filters?.kanban_filters?.sub_group_by || [],
    };

    // Get the view details if the view is not a static view
    if (STATIC_VIEW_TYPES.includes(viewId) === false) {
      // PROJECTZERO-PATCH(W24) begin: the detail store also removes a view when access is revoked.
      const savedView = await this.rootIssueStore.rootStore.globalView.fetchGlobalViewDetails(workspaceSlug, viewId);
      // PROJECTZERO-PATCH(W24) end
      richFilters = savedView?.rich_filters;
      displayFilters = this.computedDisplayFilters(savedView?.display_filters, {
        layout: EIssueLayoutTypes.SPREADSHEET,
        order_by: "-created_at",
      });
      displayProperties = this.computedDisplayProperties(savedView?.display_properties);
    }

    displayFilters = workDisplay(displayFilters, EIssueLayoutTypes.SPREADSHEET); // PROJECTZERO-PATCH(W38)

    runInAction(() => {
      delete this.selectedProject[viewId]; // PROJECTZERO-PATCH(W42)
      set(this.filters, [viewId, "richFilters"], richFilters);
      set(this.filters, [viewId, "displayFilters"], displayFilters);
      set(this.filters, [viewId, "displayProperties"], displayProperties);
      set(this.filters, [viewId, "kanbanFilters"], kanbanFilters);
    });
  };

  // PROJECTZERO-PATCH(W42) begin
  // Keep the project picker independent from the editable filter tree during a visit.
  selectProject: IWorkspaceIssuesFilter["selectProject"] = (workspaceSlug, viewId, project) => {
    runInAction(() => {
      this.selectedProject[viewId] = project ?? undefined;
    });
    this.rootIssueStore.workspaceIssues.fetchIssuesWithExistingPagination(workspaceSlug, viewId, "mutation");
  };
  // PROJECTZERO-PATCH(W42) end

  /**
   * NOTE: This method is designed as a fallback function for the work item filter store.
   * Only use this method directly when initializing filter instances.
   * For regular filter updates, use this method as a fallback function for the work item filter store methods instead.
   */
  updateFilterExpression: IWorkspaceIssuesFilter["updateFilterExpression"] = async (workspaceSlug, viewId, filters) => {
    try {
      runInAction(() => {
        set(this.filters, [viewId, "richFilters"], filters);
      });

      this.rootIssueStore.workspaceIssues.fetchIssuesWithExistingPagination(workspaceSlug, viewId, "mutation");
    } catch (error) {
      console.log("error while updating rich filters", error);
      throw error;
    }
  };

  updateFilters: IWorkspaceIssuesFilter["updateFilters"] = async (workspaceSlug, projectId, type, filters, viewId) => {
    try {
      const issueFilters = this.getIssueFilters(viewId);

      if (!issueFilters) return;
      const temporary = isFindVisit(this.filters[viewId]) || !STATIC_VIEW_TYPES.includes(viewId); // PROJECTZERO-PATCH(W34) // PROJECTZERO-PATCH(W38)

      const _filters = {
        richFilters: issueFilters.richFilters,
        displayFilters: issueFilters.displayFilters as IIssueDisplayFilterOptions,
        displayProperties: issueFilters.displayProperties as IIssueDisplayProperties,
        kanbanFilters: issueFilters.kanbanFilters as TIssueKanbanFilters,
      };

      switch (type) {
        case EIssueFilterType.DISPLAY_FILTERS: {
          // PROJECTZERO-PATCH(W38) begin
          const previous = _filters.displayFilters;
          const display = workDisplay(
            { ...previous, ...(filters as IIssueDisplayFilterOptions) },
            EIssueLayoutTypes.SPREADSHEET
          );
          _filters.displayFilters = display;
          runInAction(() => {
            set(this.filters, [viewId, "displayFilters"], display);
          });
          // A layout switch mounts a new renderer with its own pagination and grouping.
          if (display.layout !== previous.layout) this.rootIssueStore.workspaceIssues.clear();
          else if (
            display.group_by === previous.group_by &&
            display.sub_group_by === previous.sub_group_by &&
            display.calendar?.layout === previous.calendar?.layout
          ) {
            this.rootIssueStore.workspaceIssues.fetchIssuesWithExistingPagination(workspaceSlug, viewId, "mutation");
          }
          // PROJECTZERO-PATCH(W38) end

          if (!temporary)
            // PROJECTZERO-PATCH(W34)
            this.handleIssuesLocalFilters.set(
              // PROJECTZERO-PATCH(W38)
              EIssuesStoreType.GLOBAL,
              type,
              workspaceSlug,
              viewId,
              this.rootIssueStore.currentUserId,
              {
                display_filters: _filters.displayFilters,
              }
            );
          break;
        }
        case EIssueFilterType.DISPLAY_PROPERTIES: {
          const updatedDisplayProperties = filters as IIssueDisplayProperties;
          _filters.displayProperties = { ..._filters.displayProperties, ...updatedDisplayProperties };

          runInAction(() => {
            Object.keys(updatedDisplayProperties).forEach((_key) => {
              set(
                this.filters,
                [viewId, "displayProperties", _key],
                updatedDisplayProperties[_key as keyof IIssueDisplayProperties]
              );
            });
            if (!temporary)
              // PROJECTZERO-PATCH(W34)
              this.handleIssuesLocalFilters.set(
                // PROJECTZERO-PATCH(W38)
                EIssuesStoreType.GLOBAL,
                type,
                workspaceSlug,
                viewId,
                this.rootIssueStore.currentUserId,
                {
                  display_properties: _filters.displayProperties,
                }
              );
          });
          break;
        }

        case EIssueFilterType.KANBAN_FILTERS: {
          const updatedKanbanFilters = filters as TIssueKanbanFilters;
          _filters.kanbanFilters = { ..._filters.kanbanFilters, ...updatedKanbanFilters };

          const currentUserId = this.rootIssueStore.currentUserId;
          if (currentUserId && !temporary)
            // PROJECTZERO-PATCH(W34)
            this.handleIssuesLocalFilters.set(
              // PROJECTZERO-PATCH(W38)
              EIssuesStoreType.GLOBAL,
              type,
              workspaceSlug,
              viewId,
              this.rootIssueStore.currentUserId,
              {
                kanban_filters: _filters.kanbanFilters,
              }
            );

          runInAction(() => {
            Object.keys(updatedKanbanFilters).forEach((_key) => {
              set(
                this.filters,
                [viewId, "kanbanFilters", _key],
                updatedKanbanFilters[_key as keyof TIssueKanbanFilters]
              );
            });
          });

          break;
        }
        default:
          break;
      }
    } catch (error) {
      if (viewId) this.fetchFilters(workspaceSlug, viewId);
      throw error;
    }
  };
}
