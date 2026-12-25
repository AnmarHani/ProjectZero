// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TStateGroups } from "@plane/types";
import type { TPlace } from "@/projectzero/services/access.service";
import type { TName } from "@/projectzero/services/me.service";
import { PzApiService } from "@/projectzero/services/pz-api.service";

export type TStatusName = Pick<TName, "en" | "ar">;
export type TStatus = {
  id: string;
  name: TStatusName;
  label: string;
  group: TStateGroups;
  color: string;
  default: boolean;
  items: number;
};
export type TStatusSet = {
  id: string;
  name: TStatusName;
  label: string;
  scope: { kind: "organization" | "department" | "project"; id: string | null; label: string };
  is_standard: boolean;
  used_by: number;
  can: ("change" | "delete")[];
  statuses: TStatus[];
};
export type TProjectStatusSet = { set: TStatusSet; can: "use_another"[] };
export type TStatusPlace = Extract<TPlace, { organization: true } | { department: string } | { project: string }>;
type TMappedStatus = Pick<TStatus, "id" | "label" | "group">;
export type TStatusPreview = {
  token: string;
  map: { from: TMappedStatus; to: TMappedStatus | null; items: number }[];
};

const base = "/status-sets/";
const projectSet = (project: string) => `/projects/${project}/status-set/`;
const statuses = (set: string) => `${base}${set}/statuses/`;

class StatusSetService extends PzApiService {
  list(place: TStatusPlace) {
    return this.call<TStatusSet[]>("get", base, undefined, { params: { place: JSON.stringify(place) } });
  }

  create(place: TStatusPlace, name: TStatusName, copyOf?: string) {
    return this.call<TStatusSet>("post", base, { place, name, ...(copyOf && { copy_of: copyOf }) });
  }

  rename(set: string, name: TStatusName) {
    return this.call<TStatusSet>("patch", `${base}${set}/`, { name });
  }

  remove(set: string) {
    return this.call<void>("delete", `${base}${set}/`);
  }

  addStatus(set: string, status: Pick<TStatus, "name" | "color" | "group">) {
    return this.call<TStatusSet>("post", statuses(set), status);
  }

  updateStatus(set: string, status: string, fields: Partial<Pick<TStatus, "color" | "name" | "default">>) {
    return this.call<TStatusSet>("patch", `${statuses(set)}${status}/`, fields);
  }

  removeStatus(set: string, status: string, moveTo?: string) {
    return this.call<void>("delete", `${statuses(set)}${status}/`, undefined, { params: { move_to: moveTo } });
  }

  order(set: string, ids: string[]) {
    return this.call<TStatusSet>("put", `${base}${set}/order/`, { statuses: ids });
  }

  current(project: string) {
    return this.call<TProjectStatusSet>("get", projectSet(project));
  }

  preview(project: string, set: string) {
    return this.call<TStatusPreview>("get", projectSet(project) + "preview/", undefined, { params: { set } });
  }

  useSet(project: string, set: string, token: string, map: Record<string, string>) {
    return this.call<TProjectStatusSet>("put", projectSet(project), { set, token, map });
  }
}

export const statusSetService = new StatusSetService();
