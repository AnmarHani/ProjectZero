/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { set, isEqual } from "lodash-es";
import { action, computed, makeObservable, observable, runInAction } from "mobx";
import { computedFn } from "mobx-utils";
// plane imports
import type { IWorkspaceView } from "@plane/types";
// PROJECTZERO-PATCH(W24) begin
import { labelSearchText, shownLabel } from "@/projectzero/i18n/state-name";
import { isClosedView } from "@/projectzero/components/views/access";
import { canDeleteView } from "@/projectzero/components/views/sharing";
// PROJECTZERO-PATCH(W24) end
// services
import { WorkspaceService } from "@/services/workspace.service";
// store
import type { CoreRootStore } from "./root.store";

export interface IGlobalViewStore {
  // observables
  globalViewMap: Record<string, IWorkspaceView>;
  // computed
  currentWorkspaceViews: string[] | null;
  // computed actions
  getSearchedViews: (searchQuery: string) => string[] | null;
  getViewDetailsById: (viewId: string) => IWorkspaceView | null;
  // fetch actions
  fetchAllGlobalViews: (workspaceSlug: string) => Promise<IWorkspaceView[]>;
  fetchGlobalViewDetails: (workspaceSlug: string, viewId: string) => Promise<IWorkspaceView>;
  // crud actions
  createGlobalView: (workspaceSlug: string, data: Partial<IWorkspaceView>) => Promise<IWorkspaceView>;
  updateGlobalView: (
    workspaceSlug: string,
    viewId: string,
    data: Partial<IWorkspaceView>,
    shouldSyncFilters?: boolean
  ) => Promise<IWorkspaceView | undefined>;
  deleteGlobalView: (workspaceSlug: string, viewId: string) => Promise<any>;
}

export class GlobalViewStore implements IGlobalViewStore {
  // observables
  globalViewMap: Record<string, IWorkspaceView> = {};
  // root store
  rootStore;
  // services
  workspaceService;

  constructor(_rootStore: CoreRootStore) {
    makeObservable(this, {
      // observables
      globalViewMap: observable,
      // computed
      currentWorkspaceViews: computed,
      // actions
      fetchAllGlobalViews: action,
      fetchGlobalViewDetails: action,
      deleteGlobalView: action,
      updateGlobalView: action,
      createGlobalView: action,
    });

    // root store
    this.rootStore = _rootStore;
    // services
    this.workspaceService = new WorkspaceService();

    this.createGlobalView = this.createGlobalView.bind(this);
    this.updateGlobalView = this.updateGlobalView.bind(this);
  }

  /**
   * @description returns list of views for current workspace
   */
  get currentWorkspaceViews() {
    const currentWorkspaceDetails = this.rootStore.workspaceRoot.currentWorkspace;
    if (!currentWorkspaceDetails) return null;

    return (
      Object.keys(this.globalViewMap ?? {})?.filter(
        (viewId) => this.globalViewMap[viewId]?.workspace === currentWorkspaceDetails.id
      ) ?? null
    );
  }

  /**
   * @description returns list of views for current workspace based on search query
   * @param searchQuery
   * @returns
   */
  getSearchedViews = computedFn((searchQuery: string) => {
    const currentWorkspaceDetails = this.rootStore.workspaceRoot.currentWorkspace;
    if (!currentWorkspaceDetails) return null;

    return (
      Object.keys(this.globalViewMap ?? {})?.filter(
        (viewId) =>
          this.globalViewMap[viewId]?.workspace === currentWorkspaceDetails.id &&
          labelSearchText(this.globalViewMap[viewId]).toLowerCase().includes(searchQuery.toLowerCase())
      ) ?? null
    );
  });

  /**
   * @description returns view details for given viewId
   * @param viewId
   */
  // PROJECTZERO-PATCH(W24) begin
  getViewDetailsById = computedFn((viewId: string): IWorkspaceView | null => {
    const view = this.globalViewMap[viewId];
    return view ? shownLabel(view) : null;
  });
  // PROJECTZERO-PATCH(W24) end

  /**
   * @description fetch all global views for given workspace
   * @param workspaceSlug
   */
  fetchAllGlobalViews = async (workspaceSlug: string): Promise<IWorkspaceView[]> =>
    await this.workspaceService.getAllViews(workspaceSlug).then((response) => {
      runInAction(() => {
        // PROJECTZERO-PATCH(W24) begin: discard views no longer shared with the signed-in person.
        const visible = new Set(response.map((view) => view.id));
        const current = this.rootStore.workspaceRoot.currentWorkspace;
        if (current?.slug === workspaceSlug) {
          for (const view of Object.values(this.globalViewMap)) {
            if (view.workspace === current.id && !visible.has(view.id)) this.forgetView(view.id);
          }
        }
        // PROJECTZERO-PATCH(W24) end
        response.forEach((view) => {
          set(this.globalViewMap, view.id, view);
        });
      });
      return response;
    });

  /**
   * @description fetch view details for given viewId
   * @param viewId
   */
  // PROJECTZERO-PATCH(W24) begin
  fetchGlobalViewDetails = async (workspaceSlug: string, viewId: string): Promise<IWorkspaceView> => {
    try {
      const response = await this.workspaceService.getViewDetails(workspaceSlug, viewId);
      runInAction(() => {
        set(this.globalViewMap, [viewId], response);
      });
      return response;
    } catch (error) {
      if (isClosedView(error)) runInAction(() => this.forgetView(viewId));
      throw error;
    }
  };

  private forgetView(viewId: string) {
    delete this.globalViewMap[viewId];
    delete this.rootStore.issue.workspaceIssuesFilter.filters[viewId];
    if (this.rootStore.router.globalViewId === viewId) this.rootStore.issue.workspaceIssues.clear();
  }
  // PROJECTZERO-PATCH(W24) end

  /**
   * @description create new global view
   * @param workspaceSlug
   * @param data
   */
  async createGlobalView(workspaceSlug: string, data: Partial<IWorkspaceView>) {
    try {
      const response = await this.workspaceService.createView(workspaceSlug, data);
      runInAction(() => {
        set(this.globalViewMap, response.id, response);
      });

      return response;
    } catch (error) {
      console.error(error);
      throw error;
    }
  }

  /**
   * @description update global view
   * @param workspaceSlug
   * @param viewId
   * @param data
   */
  async updateGlobalView(
    workspaceSlug: string,
    viewId: string,
    data: Partial<IWorkspaceView>,
    shouldSyncFilters: boolean = true
  ): Promise<IWorkspaceView | undefined> {
    // PROJECTZERO-PATCH(W24) begin: keep the last accepted rights and labels until a save succeeds.
    const currentViewData = this.globalViewMap[viewId];
    if (currentViewData?.pz?.can_change === false) throw new Error("View is read-only");
    const currentView = await this.workspaceService.updateView(workspaceSlug, viewId, data);
    runInAction(() => {
      set(this.globalViewMap, viewId, currentView);
    });
    // PROJECTZERO-PATCH(W24) end

    // applying the filters in the global view
    if (shouldSyncFilters && !isEqual(currentViewData?.rich_filters || {}, currentView?.rich_filters || {})) {
      await this.rootStore.issue.workspaceIssuesFilter.updateFilterExpression(
        workspaceSlug,
        viewId,
        currentView?.rich_filters || {}
      );
      this.rootStore.issue.workspaceIssues.fetchIssuesWithExistingPagination(workspaceSlug, viewId, "mutation");
    }
    return currentView;
  }

  /**
   * @description delete global view
   * @param workspaceSlug
   * @param viewId
   */
  deleteGlobalView = async (workspaceSlug: string, viewId: string): Promise<any> => {
    if (!canDeleteView(this.globalViewMap[viewId], true)) throw new Error("Cannot delete view"); // PROJECTZERO-PATCH(W24)
    await this.workspaceService.deleteView(workspaceSlug, viewId);
    runInAction(() => {
      this.forgetView(viewId);
    });
  };
}
