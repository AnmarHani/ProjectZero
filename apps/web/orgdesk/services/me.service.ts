// SPDX-License-Identifier: AGPL-3.0-only

import type { TOrgdeskSettingsPage } from "@plane/types";
import { OdApiService } from "./od-api.service";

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
  settings_pages: TOrgdeskSettingsPage[];
  general_editable: boolean;
  members_manage: boolean;
};

class MeService extends OdApiService {
  load = () => this.call<TMe>("get", "/me/");
}

export const meService = new MeService();
