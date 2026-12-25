/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { PzApiService } from "./pz-api.service";

/** `color` is empty while nobody has chosen one. */
export type TTaskTypeInput = { name_en: string; name_ar: string; is_milestone: boolean; color: string };
export type TTaskType = TTaskTypeInput & { id: string; is_active: boolean };
/** With those that are switched off: work items keep them. */
export type TTaskTypes = { results: TTaskType[]; can_manage: boolean };
export type TTemplateType = TTaskType & { key: string; scope: "builtin" | "department" | "project" };
export type TAssignment = { type_id: string | null; applicable: boolean; can_edit: boolean };

const typesPath = (projectId: string) => `/projects/${projectId}/task-types/`;
const itemPath = (projectId: string, issueId: string) => `/projects/${projectId}/items/${issueId}/task-type/`;

class TaskTypesService extends PzApiService {
  list = (projectId: string) => this.call<TTaskTypes>("get", typesPath(projectId));

  forTemplate = (projectId: string) =>
    this.call<{ results: TTemplateType[] }>("get", typesPath(projectId), undefined, { params: { template: 1 } });

  save = (projectId: string, input: TTaskTypeInput & { is_active?: boolean }, typeId?: string) =>
    typeId
      ? this.call<TTaskType>("put", `${typesPath(projectId)}${typeId}/`, input)
      : this.call<TTaskType>("post", typesPath(projectId), input);

  order = (projectId: string, order: string[]) => this.call<TTaskTypes>("put", typesPath(projectId), { order });

  read = (projectId: string, issueId: string) => this.call<TAssignment>("get", itemPath(projectId, issueId));

  assign = (projectId: string, issueId: string, typeId: string | null) =>
    this.call<TAssignment>("put", itemPath(projectId, issueId), { type_id: typeId });
}

export const taskTypesService = new TaskTypesService();
