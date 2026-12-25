// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";

export type TOrgSettings = {
  default_locale: "en" | "ar";
  timezone: string;
  currency: string;
  /** What automations may do: call other services, write to addresses outside, run scripts. */
  automation_web: boolean;
  automation_email_outside: boolean;
  automation_scripts: boolean;
};

class OrgSettingsService extends PzApiService {
  load = () => this.call<TOrgSettings>("get", "/settings/organization/");
  change = (values: Partial<TOrgSettings>) => this.call<TOrgSettings>("put", "/settings/organization/", values);
}

export const orgSettingsService = new OrgSettingsService();
