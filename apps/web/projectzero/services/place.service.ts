// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TName } from "./me.service";
import { PzApiService } from "./pz-api.service";

/** A folder, or something that stands in a folder or directly in a department. `can` is what the reader may do now. */
export type TNode = {
  kind: "folder" | "project" | "list" | "type";
  id: string;
  label: string;
  can: string[];
  /** Of a folder only. */
  children?: TNode[];
  logo_props?: TLogoProps;
};

export type TTreeDepartment = {
  id: string;
  code: string;
  label: string;
  can: string[];
  /** How many wait for work, or null for who may not see the requests of the department. */
  requests: { open: number } | null;
  children: TNode[];
};

/** Every place that the reader has a role on. `projects` are in no department. */
export type TTree = { can: string[]; departments: TTreeDepartment[]; projects: TNode[] };

/** Without a department it becomes a shared project. It goes before another one there, or last. */
export type TMove = Pick<TNode, "kind" | "id"> & {
  department: string | null;
  folder: string | null;
  before: string | null;
};

export type TMoveLine = {
  who: { kind: "person" | "team" | "department" | "everyone"; id: string | null; label: string; people: number };
  role: { key: string | null; name: string };
  source: { kind: string; place: string };
};

type TMoveStatus = { id: string; label: string; group: string };
export type TStatusMap = Record<string, Record<string, string>>;
export type TMoveStatuses = {
  set: { id: string; label: string };
  options: TMoveStatus[];
  map: {
    project: { id: string; label: string };
    from: TMoveStatus;
    to: TMoveStatus | null;
    items: number;
  }[];
};

export type TMovePreview = {
  token: string;
  gain: TMoveLine[];
  lose: TMoveLine[];
  keep: TMoveLine[];
  gain_people: number;
  lose_people: number;
  keep_people: number;
  statuses: TMoveStatuses | null;
  labels: Record<
    "stay" | "go" | "arrive",
    { id: string; label: string; project: { id: string; label: string } }[]
  > | null;
  told: { kind: string; id: string; label: string }[];
};

/** Where a new project or list is made. Plane's address for a new project takes it along. */
export type TNewPlace = { kind: "project" | "list"; department: string | null; folder: string | null };

export type TFolder = { id: string; name: TName };
type TFolderName = Omit<TName, "label">;

class PlaceService extends PzApiService {
  tree = () => this.call<TTree>("get", "/tree/");
  changeKind = (id: string, kind: "project" | "list") =>
    this.call<{ kind: "project" | "list" }>("put", `/projects/${id}/kind/`, { kind });
  preview = (to: TMove) => this.call<TMovePreview>("get", "/places/preview/", undefined, { params: to });
  move = (to: TMove, token?: string, reason?: string, status_map?: TStatusMap) =>
    this.call<void>("put", "/places/", { ...to, token, reason, status_map });

  folder = (id: string) => this.call<TFolder>("get", `/folders/${id}/`);
  createFolder = (departmentId: string | undefined, name: TFolderName) =>
    this.call<TFolder>("post", departmentId ? `/departments/${departmentId}/folders/` : "/folders/", { name });
  renameFolder = (id: string, name: TFolderName) => this.call<TFolder>("patch", `/folders/${id}/`, { name });
  deleteFolder = (id: string) => this.call<void>("delete", `/folders/${id}/`);
}

export const placeService = new PlaceService();
