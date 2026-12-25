/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import { PanelText } from "@/projectzero/your-work/panel"; // PROJECTZERO-PATCH(W30)

export function LinksEmptyState() {
  const { t } = useTranslation();
  return <PanelText>{t("pz-your-work:links.empty")}</PanelText>; // PROJECTZERO-PATCH(W30): one line
}
