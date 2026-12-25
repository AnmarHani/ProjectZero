/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { GROUPED_PROJECT_SETTINGS } from "@plane/constants"; // PROJECTZERO-PATCH(W27)
import { useTranslation } from "@plane/i18n";
// components
import type { TPowerKContext } from "@/components/power-k/core/types";
import { PowerKSettingsMenu } from "@/components/power-k/menus/settings";
import { PROJECT_SETTINGS_ICONS } from "@/components/settings/project/sidebar/item-icon";
// hooks
import { useProjectSettingsPages } from "@/projectzero/settings/project-pages"; // PROJECTZERO-PATCH(W27)

type Props = {
  context: TPowerKContext;
  handleSelect: (href: string) => void;
};

export const PowerKOpenProjectSettingsMenu = observer(function PowerKOpenProjectSettingsMenu(props: Props) {
  const { context, handleSelect } = props;
  // plane hooks
  const { t } = useTranslation();
  // store hooks
  const { workspaceSlug, projectId } = context.params;
  const canOpen = useProjectSettingsPages(workspaceSlug?.toString(), projectId?.toString()); // PROJECTZERO-PATCH(W27)
  // derived values
  const settingsList = Object.values(GROUPED_PROJECT_SETTINGS).flat().filter(canOpen); // PROJECTZERO-PATCH(W27)
  // oxlint-disable-next-line oxc/no-map-spread -- PROJECTZERO-PATCH(W27): Plane's own line, checked since this file is patched
  const settingsListWithIcons = settingsList.map((setting) => ({
    ...setting,
    label: t(setting.i18n_label),
    icon: PROJECT_SETTINGS_ICONS[setting.key],
  }));

  return <PowerKSettingsMenu settings={settingsListWithIcons} onSelect={(setting) => handleSelect(setting.href)} />;
});
