/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { computed, makeObservable } from "mobx";
import { computedFn } from "mobx-utils";
// constants
import { EPageAccess, EUserPermissions } from "@plane/constants";
import type { TPage } from "@plane/types";
// plane web store
import type { RootStore } from "@/store/root.store";
// services
import { ProjectPageService } from "@/services/page";
const projectPageService = new ProjectPageService();
// store
import { BasePage } from "./base-page";
import type { TPageInstance } from "./base-page";

export type TProjectPage = TPageInstance;

export class ProjectPage extends BasePage implements TProjectPage {
  constructor(store: RootStore, page: TPage) {
    // required fields for API calls
    // PROJECTZERO-PATCH(W39) begin: use the active project even when this page instance was loaded through another link.
    const address = () => {
      const { workspaceSlug, projectId } = store.router;
      const destination = projectId ?? page.project_ids?.[0];
      if (!workspaceSlug || !destination || !page.id) throw new Error("Missing required fields.");
      return [workspaceSlug, destination, page.id] as const;
    };
    // initialize base instance
    super(store, page, {
      update: (payload) => projectPageService.update(...address(), payload),
      updateDescription: async (document) => {
        await projectPageService.updateDescription(...address(), document);
      },
      updateAccess: async (payload) => {
        await projectPageService.updateAccess(...address(), payload);
      },
      lock: async () => {
        await projectPageService.lock(...address());
      },
      unlock: async () => {
        await projectPageService.unlock(...address());
      },
      archive: () => projectPageService.archive(...address()),
      restore: async () => {
        await projectPageService.restore(...address());
      },
      duplicate: () => projectPageService.duplicate(...address()),
    });
    // PROJECTZERO-PATCH(W39) end
    makeObservable(this, {
      // computed
      canCurrentUserAccessPage: computed,
      canCurrentUserEditPage: computed,
      canCurrentUserDuplicatePage: computed,
      canCurrentUserLockPage: computed,
      canCurrentUserChangeAccess: computed,
      canCurrentUserArchivePage: computed,
      canCurrentUserDeletePage: computed,
      canCurrentUserFavoritePage: computed,
      canCurrentUserMovePage: computed,
      isContentEditable: computed,
    });
  }

  private getHighestRoleAcrossProjects = computedFn((): EUserPermissions | undefined => {
    // PROJECTZERO-PATCH(W39) begin
    const { workspaceSlug, projectId } = this.rootStore.router;
    if (!workspaceSlug || !this.project_ids?.length) return;
    if (projectId)
      return this.rootStore.user.permission.getProjectRoleByWorkspaceSlugAndProjectId(workspaceSlug, projectId);
    // PROJECTZERO-PATCH(W39) end
    let highestRole: EUserPermissions | undefined = undefined;
    this.project_ids.forEach((linkedProject) => {
      // PROJECTZERO-PATCH(W39)
      const currentUserProjectRole = this.rootStore.user.permission.getProjectRoleByWorkspaceSlugAndProjectId(
        workspaceSlug?.toString() || "",
        linkedProject?.toString() || "" // PROJECTZERO-PATCH(W39)
      );
      if (currentUserProjectRole) {
        if (!highestRole) highestRole = currentUserProjectRole;
        else if (currentUserProjectRole > highestRole) highestRole = currentUserProjectRole;
      }
    });
    return highestRole;
  });

  /**
   * @description returns true if the current logged in user can access the page
   */
  get canCurrentUserAccessPage() {
    const isPagePublic = this.access === EPageAccess.PUBLIC;
    return isPagePublic || this.isCurrentUserOwner;
  }

  /**
   * @description returns true if the current logged in user can edit the page
   */
  get canCurrentUserEditPage() {
    const highestRole = this.getHighestRoleAcrossProjects();
    const isPagePublic = this.access === EPageAccess.PUBLIC;
    return !!highestRole && highestRole >= EUserPermissions.MEMBER && (isPagePublic || this.isCurrentUserOwner); // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the current logged in user can create a duplicate the page
   */
  get canCurrentUserDuplicatePage() {
    return this.canCurrentUserEditPage; // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the current logged in user can lock the page
   */
  get canCurrentUserLockPage() {
    const highestRole = this.getHighestRoleAcrossProjects();
    return this.canCurrentUserEditPage && (this.isCurrentUserOwner || highestRole === EUserPermissions.ADMIN); // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the current logged in user can change the access of the page
   */
  get canCurrentUserChangeAccess() {
    const highestRole = this.getHighestRoleAcrossProjects();
    return this.isCurrentUserOwner && !!highestRole && highestRole >= EUserPermissions.MEMBER; // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the current logged in user can archive the page
   */
  get canCurrentUserArchivePage() {
    const highestRole = this.getHighestRoleAcrossProjects();
    return this.canCurrentUserEditPage && (this.isCurrentUserOwner || highestRole === EUserPermissions.ADMIN); // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the current logged in user can delete the page
   */
  get canCurrentUserDeletePage() {
    const highestRole = this.getHighestRoleAcrossProjects();
    return this.canCurrentUserEditPage && (this.isCurrentUserOwner || highestRole === EUserPermissions.ADMIN); // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the current logged in user can favorite the page
   */
  get canCurrentUserFavoritePage() {
    const highestRole = this.getHighestRoleAcrossProjects();
    return !!highestRole && highestRole >= EUserPermissions.MEMBER;
  }

  /**
   * @description returns true if the current logged in user can move the page
   */
  get canCurrentUserMovePage() {
    const highestRole = this.getHighestRoleAcrossProjects();
    return this.canCurrentUserEditPage && (this.isCurrentUserOwner || highestRole === EUserPermissions.ADMIN); // PROJECTZERO-PATCH(W39)
  }

  /**
   * @description returns true if the page can be edited
   */
  get isContentEditable() {
    return !this.archived_at && !this.is_locked && this.canCurrentUserEditPage; // PROJECTZERO-PATCH(W39)
  }

  getRedirectionLink = computedFn(() => {
    const { workspaceSlug } = this.rootStore.router;
    return `/${workspaceSlug}/projects/${this.project_ids?.[0]}/pages/${this.id}`;
  });
}
