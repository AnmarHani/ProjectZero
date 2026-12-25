/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { ENotificationTab } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
// hooks
import { useWorkspaceNotifications } from "@/hooks/store/notifications"; // PROJECTZERO-PATCH(W13)

type TNotificationEmptyStateProps = {
  currentNotificationTab: ENotificationTab;
};

export const NotificationEmptyState = observer(function NotificationEmptyState({
  currentNotificationTab,
}: TNotificationEmptyStateProps) {
  // plane imports
  const { t } = useTranslation();
  // PROJECTZERO-PATCH(W13) begin
  const { type } = useWorkspaceNotifications().filters;
  const isOnlyRequests = type.requests && Object.values(type).filter(Boolean).length === 1;
  // PROJECTZERO-PATCH(W13) end

  return (
    <>
      <EmptyStateCompact
        assetKey="inbox"
        assetClassName="size-24"
        title={
          currentNotificationTab === ENotificationTab.ALL
            ? isOnlyRequests // PROJECTZERO-PATCH(W13)
              ? t("pz-request-notices:none") // PROJECTZERO-PATCH(W13)
              : t("workspace_empty_state.inbox_sidebar_all.title")
            : t("workspace_empty_state.inbox_sidebar_mentions.title")
        }
        className="max-w-none px-5"
      />
    </>
  );
});
