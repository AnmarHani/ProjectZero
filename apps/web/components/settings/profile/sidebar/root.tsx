/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { ScrollArea } from "@makeplane/propel/components/scroll-area";
import { SelectField } from "@makeplane/propel/components/select-field";
import { GROUPED_PROFILE_SETTINGS, PROFILE_SETTINGS_CATEGORIES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TProfileSettingsTabs } from "@plane/types";
import { cn } from "@plane/utils";
// local imports
import { ProfileSettingsSidebarHeader } from "./header";
import { ProfileSettingsSidebarItemCategories } from "./item-categories";

type Props = {
  activeTab: TProfileSettingsTabs;
  className?: string;
  updateActiveTab: (tab: TProfileSettingsTabs) => void;
};

export function ProfileSettingsSidebarRoot(props: Props) {
  const { activeTab, className, updateActiveTab } = props;

  return (
    <div
      className={cn(
        "flex min-h-0 shrink-0 flex-col overflow-hidden border-e border-e-subtle bg-surface-1 px-3 py-4",
        className
      )}
    >
      <ScrollArea orientation="vertical" size="sm">
        <ProfileSettingsSidebarHeader />
        <ProfileSettingsSidebarItemCategories activeTab={activeTab} updateActiveTab={updateActiveTab} />
      </ScrollArea>
    </div>
  );
}

// PROJECTZERO-PATCH(W11): The same compact tab selector fits the profile page and dialog on phones.
export function ProfileSettingsTabSelect({ activeTab, updateActiveTab }: Pick<Props, "activeTab" | "updateActiveTab">) {
  const { t } = useTranslation();

  return (
    <SelectField
      size="lg"
      width="fit"
      aria-label={t("profile_settings")}
      value={activeTab}
      onValueChange={(tab) => {
        if (tab !== null) updateActiveTab(tab);
      }}
      options={PROFILE_SETTINGS_CATEGORIES.flatMap((category) => GROUPED_PROFILE_SETTINGS[category]).map((tab) => ({
        value: tab.key,
        label: t(tab.i18n_label),
      }))}
    />
  );
}
