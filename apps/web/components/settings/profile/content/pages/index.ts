/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { lazy } from "react";
// plane imports
import type { TProfileSettingsTabs } from "@plane/types";

export const PROFILE_SETTINGS_PAGES_MAP: Record<TProfileSettingsTabs, React.LazyExoticComponent<React.FC>> = {
  general: lazy(() => import("./general").then((m) => ({ default: m.GeneralProfileSettings }))),
  preferences: lazy(() => import("./preferences").then((m) => ({ default: m.PreferencesProfileSettings }))),
  notifications: lazy(() => import("./notifications").then((m) => ({ default: m.NotificationsProfileSettings }))),
  security: lazy(() => import("./security").then((m) => ({ default: m.SecurityProfileSettings }))),
  // PROJECTZERO-PATCH(W48) begin
  "connected-apps": lazy(() =>
    import("@/projectzero/connected-apps/personal-apps").then((m) => ({ default: m.PersonalApps }))
  ),
  // PROJECTZERO-PATCH(W48) end
  // PROJECTZERO-PATCH(W100): ours, because Plane's tokens do not check our permissions
  "api-tokens": lazy(() => import("@/projectzero/tokens/my-tokens").then((m) => ({ default: m.MyTokens }))),
};
