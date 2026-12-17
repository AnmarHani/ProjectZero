// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

export type TOrgSettings = { default_locale: "en" | "ar"; timezone: string; currency: string };

class OrgSettingsService extends OdApiService {
  load = () => this.call<TOrgSettings>("get", "/settings/organization/");
  change = (values: Partial<TOrgSettings>) => this.call<TOrgSettings>("put", "/settings/organization/", values);
}

export const orgSettingsService = new OrgSettingsService();
