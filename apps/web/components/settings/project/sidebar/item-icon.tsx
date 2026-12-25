/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { IconGlyph } from "@makeplane/propel/components/icon";
import {
  AutomationsOutline, // PROJECTZERO-PATCH(W49)
  ClockOutline, // PROJECTZERO-PATCH(W93)
  CyclesOutline,
  EstimateOutline,
  IntakeOutline,
  LabelsOutline,
  MembersOutline,
  ModuleOutline,
  PagesOutline,
  PropertiesOutline, // PROJECTZERO-PATCH(W27)
  SettingsOutline, // PROJECTZERO-PATCH(W49)
  StateOutline,
  ViewsOutline,
  WorkItemsOutline, // PROJECTZERO-PATCH(W49)
} from "@makeplane/propel/icons";
// plane imports
import type { ISvgIcons } from "@plane/blocks/icons";
import type { TProjectSettingsTabs } from "@plane/types";

export const PROJECT_SETTINGS_ICONS: Record<TProjectSettingsTabs, IconGlyph | React.FC<ISvgIcons>> = {
  general: SettingsOutline, // PROJECTZERO-PATCH(W49)
  members: MembersOutline,
  features_cycles: CyclesOutline,
  features_modules: ModuleOutline,
  features_views: ViewsOutline,
  features_pages: PagesOutline,
  features_intake: IntakeOutline,
  features_time: ClockOutline, // PROJECTZERO-PATCH(W93)
  states: StateOutline,
  labels: LabelsOutline,
  estimates: EstimateOutline,
  custom_fields: PropertiesOutline, // PROJECTZERO-PATCH(W27)
  work_item_types: WorkItemsOutline, // PROJECTZERO-PATCH(W49)
  automations: AutomationsOutline, // PROJECTZERO-PATCH(W49): as in the main sidebar
};
