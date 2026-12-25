/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { NoticePreferences } from "@/projectzero/notices/preferences"; // PROJECTZERO-PATCH(W26)

export function NotificationsProfileSettings() {
  return <NoticePreferences />; // PROJECTZERO-PATCH(W26)
}
