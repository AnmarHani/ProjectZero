/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { EUserProjectRoles } from "@plane/types";
import type { TProjectSettingsItem, TProjectSettingsTabs } from "@plane/types";

// PROJECTZERO-PATCH(W49) begin: a group for everything about work items, before the features a project can do without
export enum PROJECT_SETTINGS_CATEGORY {
  GENERAL = "general",
  WORK_ITEMS = "work-items",
  FEATURES = "features",
}

export const PROJECT_SETTINGS_CATEGORIES = Object.values(PROJECT_SETTINGS_CATEGORY);

export const PROJECT_SETTINGS_CATEGORY_LABELS: Record<PROJECT_SETTINGS_CATEGORY, string> = {
  [PROJECT_SETTINGS_CATEGORY.GENERAL]: "pz-settings:sections.project",
  [PROJECT_SETTINGS_CATEGORY.WORK_ITEMS]: "pz-settings:sections.work_items",
  [PROJECT_SETTINGS_CATEGORY.FEATURES]: "common.features",
};
// PROJECTZERO-PATCH(W49) end

export const PROJECT_SETTINGS: Record<TProjectSettingsTabs, TProjectSettingsItem> = {
  general: {
    key: "general",
    i18n_label: "common.general",
    href: ``,
    access: [EUserProjectRoles.ADMIN, EUserProjectRoles.MEMBER, EUserProjectRoles.GUEST],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/`,
  },
  members: {
    key: "members",
    i18n_label: "common.members",
    href: `/members`,
    access: [EUserProjectRoles.ADMIN, EUserProjectRoles.MEMBER, EUserProjectRoles.GUEST],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/members/`,
  },
  features_cycles: {
    key: "features_cycles",
    i18n_label: "project_settings.features.cycles.short_title",
    href: `/features/cycles`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/features/cycles/`,
  },
  features_modules: {
    key: "features_modules",
    i18n_label: "project_settings.features.modules.short_title",
    href: `/features/modules`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/features/modules/`,
  },
  features_views: {
    key: "features_views",
    i18n_label: "project_settings.features.views.short_title",
    href: `/features/views`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/features/views/`,
  },
  features_pages: {
    key: "features_pages",
    i18n_label: "project_settings.features.pages.short_title",
    href: `/features/pages`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/features/pages/`,
  },
  features_intake: {
    key: "features_intake",
    i18n_label: "project_settings.features.intake.short_title",
    href: `/features/intake`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/features/intake/`,
  },
  // PROJECTZERO-PATCH(W93) begin
  features_time: {
    key: "features_time",
    i18n_label: "pz-time:feature.page",
    href: `/features/time-tracking`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/features/time-tracking/`,
  },
  // PROJECTZERO-PATCH(W93) end
  states: {
    key: "states",
    i18n_label: "pz-settings:pages.statuses", // PROJECTZERO-PATCH(W49): the word that the organization's page uses
    href: `/states`,
    access: [EUserProjectRoles.ADMIN, EUserProjectRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/states/`,
  },
  labels: {
    key: "labels",
    i18n_label: "common.labels",
    href: `/labels`,
    access: [EUserProjectRoles.ADMIN, EUserProjectRoles.MEMBER],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/labels/`,
  },
  estimates: {
    key: "estimates",
    i18n_label: "common.estimates",
    href: `/estimates`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/estimates/`,
  },
  // PROJECTZERO-PATCH(W27) begin
  custom_fields: {
    key: "custom_fields",
    i18n_label: "pz-field-settings:title",
    href: `/custom-fields`,
    access: [], // Opened by our permissions, see projectzero/settings/project-pages.ts
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/custom-fields/`,
  },
  // PROJECTZERO-PATCH(W27) end
  // PROJECTZERO-PATCH(W49) begin
  work_item_types: {
    key: "work_item_types",
    i18n_label: "pz-task-types:page.title",
    href: `/work-item-types`,
    access: [], // Opened by our permissions, see projectzero/settings/project-pages.ts
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/work-item-types/`,
  },
  // PROJECTZERO-PATCH(W49) end
  automations: {
    key: "automations",
    i18n_label: "project_settings.automations.label",
    href: `/automations`,
    access: [EUserProjectRoles.ADMIN],
    highlight: (pathname: string, baseUrl: string) => pathname === `${baseUrl}/automations/`,
  },
};

export const PROJECT_SETTINGS_FLAT_MAP: TProjectSettingsItem[] = Object.values(PROJECT_SETTINGS);

export const GROUPED_PROJECT_SETTINGS: Record<PROJECT_SETTINGS_CATEGORY, TProjectSettingsItem[]> = {
  [PROJECT_SETTINGS_CATEGORY.GENERAL]: [PROJECT_SETTINGS["general"], PROJECT_SETTINGS["members"]],
  // PROJECTZERO-PATCH(W49) begin
  [PROJECT_SETTINGS_CATEGORY.WORK_ITEMS]: [
    PROJECT_SETTINGS["states"],
    PROJECT_SETTINGS["work_item_types"],
    PROJECT_SETTINGS["custom_fields"],
    PROJECT_SETTINGS["labels"],
    PROJECT_SETTINGS["estimates"],
    PROJECT_SETTINGS["automations"],
  ],
  // PROJECTZERO-PATCH(W49) end
  [PROJECT_SETTINGS_CATEGORY.FEATURES]: [
    PROJECT_SETTINGS["features_cycles"],
    PROJECT_SETTINGS["features_modules"],
    PROJECT_SETTINGS["features_views"],
    PROJECT_SETTINGS["features_pages"],
    PROJECT_SETTINGS["features_intake"],
    PROJECT_SETTINGS["features_time"], // PROJECTZERO-PATCH(W93)
  ],
};
