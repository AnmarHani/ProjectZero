/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// local imports
import type { EUserProjectRoles } from ".";
import type { EUserWorkspaceRoles } from "./workspace";

export type TProfileSettingsTabs =
  | "general"
  | "preferences"
  | "notifications"
  | "security"
  | "connected-apps" // PROJECTZERO-PATCH(W48)
  | "api-tokens";

// PROJECTZERO-PATCH(W15) begin
/** As our server names them in `settings_pages`. */
export type TProjectZeroSettingsPage =
  | "setup-guide"
  | "departments"
  | "roles"
  | "statuses"
  | "labels"
  | "sign-in"
  | "email"
  | "ai"
  | "connected-apps"
  | "automations"
  | "audit-log"
  | "emergency-access"
  | "api"
  | "server"
  | "jobs";
export type TWorkspaceSettingsTabs = "general" | "members" | "export" | "webhooks" | TProjectZeroSettingsPage;
// PROJECTZERO-PATCH(W15) end
export type TWorkspaceSettingsItem = {
  key: TWorkspaceSettingsTabs;
  i18n_label: string;
  href: string;
  access: EUserWorkspaceRoles[];
  highlight: (pathname: string, baseUrl: string) => boolean;
};

export type TProjectSettingsTabs =
  | "general"
  | "members"
  | "features_cycles"
  | "features_modules"
  | "features_views"
  | "features_pages"
  | "features_intake"
  | "features_time" // PROJECTZERO-PATCH(W93)
  | "states"
  | "labels"
  | "estimates"
  | "custom_fields" // PROJECTZERO-PATCH(W27)
  | "work_item_types" // PROJECTZERO-PATCH(W49)
  | "automations";
export type TProjectSettingsItem = {
  key: TProjectSettingsTabs;
  i18n_label: string;
  href: string;
  access: EUserProjectRoles[];
  highlight: (pathname: string, baseUrl: string) => boolean;
};
