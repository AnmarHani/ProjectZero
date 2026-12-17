// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TName } from "./me.service";
import { OdApiService } from "./od-api.service";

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

/** Where a new project or list is made. Plane's address for a new project takes it along. */
export type TNewPlace = { kind: "project" | "list"; department: string | null; folder: string | null };

export type TFolder = { id: string; name: TName };
type TFolderName = Omit<TName, "label">;

class PlaceService extends OdApiService {
  tree = () => this.call<TTree>("get", "/tree/");
  move = (to: TMove) => this.call<void>("put", "/places/", to);

  folder = (id: string) => this.call<TFolder>("get", `/folders/${id}/`);
  createFolder = (departmentId: string, name: TFolderName) =>
    this.call<TFolder>("post", `/departments/${departmentId}/folders/`, { name });
  renameFolder = (id: string, name: TFolderName) => this.call<TFolder>("patch", `/folders/${id}/`, { name });
  deleteFolder = (id: string) => this.call<void>("delete", `/folders/${id}/`);
}

export const placeService = new PlaceService();
