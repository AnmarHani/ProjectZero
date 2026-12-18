/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TOrgdeskSettingsPage, TWorkspaceSettingsItem, TWorkspaceSettingsTabs } from "@plane/types"; // ORGDESK-PATCH(W15)
import { EUserWorkspaceRoles } from "@plane/types";

export enum WORKSPACE_SETTINGS_CATEGORY {
  ADMINISTRATION = "administration",
  FEATURES = "features",
  DEVELOPER = "developer",
}

export const WORKSPACE_SETTINGS_CATEGORIES: WORKSPACE_SETTINGS_CATEGORY[] = [
  WORKSPACE_SETTINGS_CATEGORY.ADMINISTRATION,
  WORKSPACE_SETTINGS_CATEGORY.FEATURES,
  WORKSPACE_SETTINGS_CATEGORY.DEVELOPER,
];

export const WORKSPACE_SETTINGS_CATEGORY_LABELS: Record<WORKSPACE_SETTINGS_CATEGORY, string> = {
  [WORKSPACE_SETTINGS_CATEGORY.ADMINISTRATION]: "common.administration",
  [WORKSPACE_SETTINGS_CATEGORY.FEATURES]: "common.features",
  [WORKSPACE_SETTINGS_CATEGORY.DEVELOPER]: "common.developer",
};

// ORGDESK-PATCH(W15) begin
/** Plane's levels open none of these. Our server says who sees them, see `apps/web/orgdesk/settings/pages.ts`. */
const orgdeskPage = (key: TOrgdeskSettingsPage): TWorkspaceSettingsItem => ({
  key,
  i18n_label: `od-settings:pages.${key}`,
  href: `/settings/${key}`,
  access: [],
  // A page can have pages under it, such as one department's settings (TK-427).
  highlight: (pathname: string, baseUrl: string) => pathname.startsWith(`${baseUrl}/settings/${key}/`),
});
// ORGDESK-PATCH(W15) end

export const WORKSPACE_SETTINGS: Record<TWorkspaceSettingsTabs, TWorkspaceSettingsItem> = {
  general: {
    key: "general",
    i18n_label: "workspace_settings.settings.general.title",
    href: `/settings`,
    access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/`,
  },
  members: {
    key: "members",
    i18n_label: "workspace_settings.settings.members.title",
    href: `/settings/members`,
    access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/members/`,
  },
  "billing-and-plans": {
    key: "billing-and-plans",
    i18n_label: "workspace_settings.settings.billing_and_plans.title",
    href: `/settings/billing`,
    access: [], // ORGDESK-PATCH(W15)
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/billing/`,
  },
  export: {
    key: "export",
    i18n_label: "workspace_settings.settings.exports.title",
    href: `/settings/exports`,
    access: [EUserWorkspaceRoles.ADMIN, EUserWorkspaceRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/exports/`,
  },
  webhooks: {
    key: "webhooks",
    i18n_label: "workspace_settings.settings.webhooks.title",
    href: `/settings/webhooks`,
    access: [], // ORGDESK-PATCH(W15): its addresses are off, because a webhook sends out what its maker may not read
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/settings/webhooks/`,
  },
  // ORGDESK-PATCH(W15) begin
  departments: orgdeskPage("departments"),
  roles: orgdeskPage("roles"),
  "sign-in": orgdeskPage("sign-in"),
  email: orgdeskPage("email"),
  ai: orgdeskPage("ai"),
  meetings: orgdeskPage("meetings"),
  "audit-log": orgdeskPage("audit-log"),
  jobs: orgdeskPage("jobs"),
  // ORGDESK-PATCH(W15) end
};

export const WORKSPACE_SETTINGS_ACCESS = Object.fromEntries(
  Object.entries(WORKSPACE_SETTINGS).map(([_, { href, access }]) => [href, access])
);

export const GROUPED_WORKSPACE_SETTINGS: Record<WORKSPACE_SETTINGS_CATEGORY, TWorkspaceSettingsItem[]> = {
  [WORKSPACE_SETTINGS_CATEGORY.ADMINISTRATION]: [
    WORKSPACE_SETTINGS["general"],
    WORKSPACE_SETTINGS["members"],
    // ORGDESK-PATCH(W15) begin, without billing
    WORKSPACE_SETTINGS["departments"],
    WORKSPACE_SETTINGS["roles"],
    WORKSPACE_SETTINGS["sign-in"],
    WORKSPACE_SETTINGS["email"],
    WORKSPACE_SETTINGS["ai"],
    WORKSPACE_SETTINGS["meetings"],
    WORKSPACE_SETTINGS["export"],
    WORKSPACE_SETTINGS["audit-log"],
    WORKSPACE_SETTINGS["jobs"],
    // ORGDESK-PATCH(W15) end
  ],
  [WORKSPACE_SETTINGS_CATEGORY.FEATURES]: [],
  [WORKSPACE_SETTINGS_CATEGORY.DEVELOPER]: [WORKSPACE_SETTINGS["webhooks"]],
};
