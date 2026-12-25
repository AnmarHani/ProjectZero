/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { IconGlyph } from "@makeplane/propel/components/icon";
import { BuildingOutline, ExportOutline, MembersOutline, WebhooksOutline } from "@makeplane/propel/icons";
// plane imports
import type { ISvgIcons } from "@plane/blocks/icons";
import type { TWorkspaceSettingsTabs } from "@plane/types";
import { PROJECTZERO_SETTINGS_ICONS } from "@/projectzero/settings/pages"; // PROJECTZERO-PATCH(W15)

export const WORKSPACE_SETTINGS_ICONS: Record<TWorkspaceSettingsTabs, IconGlyph | React.FC<ISvgIcons>> = {
  general: BuildingOutline,
  members: MembersOutline,
  export: ExportOutline,
  webhooks: WebhooksOutline,
  ...PROJECTZERO_SETTINGS_ICONS, // PROJECTZERO-PATCH(W15)
};
