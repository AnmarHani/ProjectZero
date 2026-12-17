// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { LockOutline } from "@makeplane/propel/icons";
import { ActivityCommentCard, ActivityCommentHeader, ActivityTimelineTimestamp } from "@plane/blocks/activity";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo, cn, getFileURL } from "@plane/utils";
import { LiteTextEditor } from "@/components/editor/lite-text";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { dateAndTime } from "@/orgdesk/i18n/dates";
import type { TRequestComment } from "@/orgdesk/services/request-comment.service";

type Props = { comment: TRequestComment; isLast: boolean };

/** One comment, in the card that Plane gives the comments of a work item. */
export const CommentItem = observer(function CommentItem({ comment, isLast }: Props) {
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { id, actor_detail: author, created_at: at, comment_html: html, od } = comment;
  const name = author?.display_name ?? "";
  return (
    <li className={cn(od.private && "[&_.bg-layer-2]:bg-accent-subtle")}>
      <ActivityCommentCard
        showConnector={!isLast}
        icon={od.private ? <LockOutline /> : undefined}
        avatar={
          <Avatar
            size="2xs"
            src={getFileURL(author?.avatar_url ?? "")}
            alt={name}
            fallback={name[0]}
            aria-hidden="true"
          />
        }
        header={
          <ActivityCommentHeader
            author={<bdi>{name}</bdi>}
            action={
              od.private ? (
                <span className="ms-0.5 inline-flex items-center gap-1 text-body-xs-medium text-secondary">
                  <LockOutline className="size-3 shrink-0" aria-hidden="true" />
                  {t("od-request-comments:private_note")}
                </span>
              ) : (
                t("od-request-comments:commented")
              )
            }
            timestamp={
              <ActivityTimelineTimestamp tooltip={dateAndTime(at)}>{calculateTimeAgo(at)}</ActivityTimelineTimestamp>
            }
          />
        }
      >
        <LiteTextEditor
          editable={false}
          id={id}
          initialValue={html}
          workspaceId={currentWorkspace?.id ?? ""}
          workspaceSlug={currentWorkspace?.slug ?? ""}
          containerClassName="p-0!"
          parentClassName="border-none"
          displayConfig={{ fontSize: "small-font" }}
        />
      </ActivityCommentCard>
    </li>
  );
});
