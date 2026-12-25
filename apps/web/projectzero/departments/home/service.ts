// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TLink } from "@/projectzero/services/branding.service";
import type { TName } from "@/projectzero/services/me.service";
import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TNode } from "@/projectzero/services/place.service";

/** A page pinned to the department. The reader may open it. */
export type TPin = {
  id: string;
  page: {
    id: string;
    name: string;
    is_private: boolean;
    updated_at: string;
    project: { id: string; identifier: string; label: string };
  };
};

/** A department's home page as the reader sees it. */
export type TDepartmentHome = {
  department: { id: string; code: string; label: string };
  about: TName;
  links: { id: string; title: TName; url: string }[];
  pins: TPin[];
  /** The request types of the department that the reader may send. */
  ask: { id: string; name: TName; icon: TLogoProps }[];
  /** As in the sidebar. */
  places: TNode[];
  can: "edit"[];
};

/** What a manager saves. Pins are page IDs, in order. */
export type THomeInput = {
  about: { en: string; ar: string };
  links: TLink[];
  pins: string[];
};

class DepartmentHomeService extends PzApiService {
  read = (departmentId: string) => this.call<TDepartmentHome>("get", `/departments/${departmentId}/home/`);
  save = (departmentId: string, home: THomeInput) =>
    this.call<TDepartmentHome>("put", `/departments/${departmentId}/home/`, home);
}

export const departmentHomeService = new DepartmentHomeService();
