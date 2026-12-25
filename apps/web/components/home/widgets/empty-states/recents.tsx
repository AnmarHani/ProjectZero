/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import { PanelText } from "@/projectzero/your-work/panel"; // PROJECTZERO-PATCH(W30)
import type { CompactAssetType } from "@plane/blocks/empty-state";

const getDisplayContent = (type: string): { assetKey: CompactAssetType; text: string } => {
  switch (type) {
    case "project":
      return {
        assetKey: "project",
        text: "home.recents.empty.project",
      };
    case "page":
      return {
        assetKey: "note",
        text: "home.recents.empty.page",
      };
    case "issue":
      return {
        assetKey: "work-item",
        text: "home.recents.empty.issue",
      };
    default:
      return {
        assetKey: "work-item",
        text: "pz-your-work:recent.empty", // PROJECTZERO-PATCH(W30)
      };
  }
};

export function RecentsEmptyState({ type }: { type: string }) {
  const { t } = useTranslation();

  const { text } = getDisplayContent(type); // PROJECTZERO-PATCH(W30)

  return <PanelText>{t(text)}</PanelText>; // PROJECTZERO-PATCH(W30): one line
}
