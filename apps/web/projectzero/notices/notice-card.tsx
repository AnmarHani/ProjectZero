// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { Row } from "@plane/blocks/layout";
import { ENotificationLoader, ENotificationQueryParamType } from "@plane/constants";
import { ClockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TProjectZeroNotice } from "@plane/types";
import { calculateTimeAgo, cn, renderFormattedDate } from "@plane/utils";
import { NotificationOption } from "@/components/workspace-notifications/sidebar/notification-card/options";
import { useWorkspaceNotifications } from "@/hooks/store/notifications";
import { useNotification } from "@/hooks/store/notifications/use-notification";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { askAgainWhenLeft, readWhenOpened } from "./reading";
import { NOTICE_ICON, REQUEST_NOTICE_ICONS } from "./request-notice";

type Props = { workspaceSlug: string; notificationId: string; notice: TProjectZeroNotice };

/** One of our notices in Plane's inbox, with the look of Plane's own. The server wrote it in the reader's language. */
export const NoticeCard = observer(function NoticeCard({ workspaceSlug, notificationId, notice }: Props) {
  const { t } = useTranslation();
  const { currentSelectedNotificationId, setCurrentSelectedNotificationId, getNotifications } =
    useWorkspaceNotifications();
  const { asJson: notification, markNotificationAsRead } = useNotification(notificationId);
  const { setPeekIssue } = useIssueDetail();
  const [isSnoozeMenuOpen, setIsSnoozeMenuOpen] = useState(false);
  const [isSnoozeDialogOpen, setIsSnoozeDialogOpen] = useState(false);

  const isSelected = currentSelectedNotificationId === notificationId;
  const isUnread = !notification.read_at;
  const { icon: Glyph, color } = REQUEST_NOTICE_ICONS[notice.kind] ?? NOTICE_ICON;
  const { project, entity_identifier: itemId } = notification;

  // What the notice asked may have been done beside the list, and the server marks it read then.
  const wasSelected = useRef(false);
  const asksAgain = askAgainWhenLeft(notice, notification.read_at);
  useEffect(() => {
    if (wasSelected.current && !isSelected && asksAgain)
      getNotifications(workspaceSlug, ENotificationLoader.MUTATION_LOADER, ENotificationQueryParamType.CURRENT).catch(
        () => undefined
      );
    wasSelected.current = isSelected;
  }, [isSelected, asksAgain, getNotifications, workspaceSlug]);

  const open = () => {
    if (isSnoozeMenuOpen || isSnoozeDialogOpen) return;
    // A work item opens beside the list. For everything else see `NoticeDetail`.
    setPeekIssue(
      notice.open?.type === "work_item" && project && itemId
        ? { workspaceSlug, projectId: project, issueId: itemId }
        : undefined
    );
    setCurrentSelectedNotificationId(notificationId);
    if (readWhenOpened(notice, notification.read_at)) void markNotificationAsRead(workspaceSlug);
  };

  return (
    <Row
      className={cn("group relative flex items-center gap-2 border-b border-subtle py-4 transition-all", {
        "bg-layer-1/30": isSelected,
      })}
    >
      {isUnread && <div className="absolute start-2 top-1/2 size-1.5 shrink-0 rounded-full bg-accent-primary" />}
      <div className="flex w-full gap-2">
        <div className="grid size-12 shrink-0 place-items-center rounded-full bg-layer-1">
          <Glyph className={cn("size-5", color)} aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex min-h-8 items-start gap-3">
            <button
              type="button"
              aria-current={isSelected}
              onClick={open}
              className={cn(
                "min-w-0 flex-1 cursor-pointer text-start break-words outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-accent-strong focus-visible:after:ring-inset",
                isUnread ? "text-body-xs-semibold text-primary" : "text-body-xs-regular text-secondary"
              )}
            >
              {isUnread && <span className="sr-only">{t("pz-notices:unread")} </span>}
              <span className="line-clamp-2">{notice.title}</span>
            </button>
            <div className="relative z-[1]">
              <NotificationOption
                workspaceSlug={workspaceSlug}
                notificationId={notificationId}
                isSnoozeStateModalOpen={isSnoozeMenuOpen}
                setIsSnoozeStateModalOpen={setIsSnoozeMenuOpen}
                customSnoozeModal={isSnoozeDialogOpen}
                setCustomSnoozeModal={setIsSnoozeDialogOpen}
              />
            </div>
          </div>
          <div className="flex items-center gap-3 text-caption-sm-regular">
            <p className="min-w-0 flex-1 truncate text-secondary">{notice.text}</p>
            <p className="flex shrink-0 items-center gap-1 text-tertiary">
              {notification.snoozed_till ? (
                <>
                  <ClockOutline className="size-4" aria-hidden="true" />
                  {t("pz-notices:until", { date: renderFormattedDate(notification.snoozed_till) ?? "" })}
                </>
              ) : (
                notification.created_at && calculateTimeAgo(notification.created_at)
              )}
            </p>
          </div>
        </div>
      </div>
    </Row>
  );
});
