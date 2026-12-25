// SPDX-License-Identifier: AGPL-3.0-only

import type { TProjectZeroSettingsPage } from "@plane/types";
import { PzApiService } from "./pz-api.service";

/** A name in both languages, and the one to show to this reader. */
export type TName = { en: string; ar: string; label: string };

/** What the signed-in person may do. The server checks every call again: this only decides what is shown. */
export type TMe = {
  id: string;
  permissions: {
    organization: string[];
    departments: Record<string, string[]>;
    folders?: Record<string, string[]>;
    projects: Record<string, string[]>;
    types?: Record<string, string[]>;
  };
  departments: { id: string; code: string; name: TName }[];
  settings_pages: TProjectZeroSettingsPage[];
  general_editable: boolean;
  members_manage: boolean;
  /** The days the organization works: 0 is Monday and 6 is Sunday. */
  working_days: number[];
  /** A server of the organization turns speech into text. Otherwise each browser does, where it can. */
  speech?: boolean;
  /** The projects that have a PDF report this person may read. */
  reports?: string[];
};

class MeService extends PzApiService {
  load = () => this.call<TMe>("get", "/me/");
}

export const meService = new MeService();
