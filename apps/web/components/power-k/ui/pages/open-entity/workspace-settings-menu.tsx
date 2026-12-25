/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane types
import { GROUPED_WORKSPACE_SETTINGS } from "@plane/constants"; // PROJECTZERO-PATCH(W15)
// components
import { useTranslation } from "@plane/i18n";
import type { TPowerKContext } from "@/components/power-k/core/types";
import { PowerKSettingsMenu } from "@/components/power-k/menus/settings";
import { WORKSPACE_SETTINGS_ICONS } from "@/components/settings/workspace/sidebar/item-icon";
// hooks
import { useSettingsPages } from "@/projectzero/settings/pages"; // PROJECTZERO-PATCH(W15)

type Props = {
  context: TPowerKContext;
  handleSelect: (href: string) => void;
};

export const PowerKOpenWorkspaceSettingsMenu = observer(function PowerKOpenWorkspaceSettingsMenu(props: Props) {
  const { context, handleSelect } = props;
  // plane hooks
  const { t } = useTranslation();
  // store hooks
  const { canOpen } = useSettingsPages(context.params.workspaceSlug?.toString()); // PROJECTZERO-PATCH(W15)
  // derived values
  const settingsList = Object.values(GROUPED_WORKSPACE_SETTINGS).flat().filter(canOpen); // PROJECTZERO-PATCH(W15)
  // oxlint-disable-next-line oxc/no-map-spread -- PROJECTZERO-PATCH(W15): Plane's own line, checked since this file is patched
  const settingsListWithIcons = settingsList.map((setting) => ({
    ...setting,
    label: t(setting.i18n_label),
    icon: WORKSPACE_SETTINGS_ICONS[setting.key],
  }));

  return <PowerKSettingsMenu settings={settingsListWithIcons} onSelect={(setting) => handleSelect(setting.href)} />;
});
