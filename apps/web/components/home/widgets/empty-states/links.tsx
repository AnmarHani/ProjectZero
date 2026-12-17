/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import { PanelText } from "@/orgdesk/your-work/panel"; // ORGDESK-PATCH(W30)

export function LinksEmptyState() {
  const { t } = useTranslation();
  return <PanelText>{t("od-your-work:links.empty")}</PanelText>; // ORGDESK-PATCH(W30): one line
}
