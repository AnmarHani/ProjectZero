// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { DeleteOutline, EditOutline, LockOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { ActivityCommentCard, ActivityCommentHeader, ActivityTimelineTimestamp } from "@plane/blocks/activity";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo, cn, getFileURL, isCommentEmpty } from "@plane/utils";
import { LiteTextEditor } from "@/components/editor/lite-text";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { FileRow } from "@/projectzero/fields/file-row";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TRequestComment } from "@/projectzero/services/request-comment.service";
import { requestFileHref } from "@/projectzero/services/request-file.service";
import type { TRequestDetail } from "../types";
import { CommentEditor } from "./comment-editor";
import { useSendFiles } from "./use-comments";
import type { useComments } from "./use-comments";

type TChanges = Pick<ReturnType<typeof useComments>, "change" | "remove">;
type Props = { request: TRequestDetail; comment: TRequestComment; isLast: boolean } & TChanges;

/** One comment, in the card that Plane gives the comments of a work item. */
export const CommentItem = observer(function CommentItem({ request, comment, isLast, change, remove }: Props) {
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { id, actor_detail: author, created_at: at, edited_at: editedAt, comment_html: html, pz } = comment;
  const name = author?.display_name ?? "";
  const [isEditing, setIsEditing] = useState(false);
  const [isAsking, setIsAsking] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const mayChange = !!pz.changeable_until && new Date(pz.changeable_until) > new Date();
  const files = pz.files ?? [];

  const deleteIt = async () => {
    setIsDeleting(true);
    try {
      await remove(id);
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-request-comments:not_deleted"),
        message: message || t("pz-common:try_again"),
      });
    }
    setIsDeleting(false);
    setIsAsking(false);
  };

  return (
    <li className={cn(pz.private && "[&_.bg-layer-2]:bg-accent-subtle")}>
      <ActivityCommentCard
        showConnector={!isLast}
        icon={pz.private ? <LockOutline /> : undefined}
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
              pz.private ? (
                <span className="ms-0.5 inline-flex items-center gap-1 text-body-xs-medium text-secondary">
                  <LockOutline className="size-3 shrink-0" aria-hidden="true" />
                  {t("pz-request-comments:private_note")}
                </span>
              ) : (
                t("pz-request-comments:commented")
              )
            }
            timestamp={
              <>
                <ActivityTimelineTimestamp tooltip={dateAndTime(at)}>{calculateTimeAgo(at)}</ActivityTimelineTimestamp>
                {editedAt && (
                  <ActivityTimelineTimestamp tooltip={dateAndTime(editedAt)}>
                    {t("pz-request-comments:edited")}
                  </ActivityTimelineTimestamp>
                )}
              </>
            }
            actions={
              mayChange &&
              !isEditing && (
                <Menu>
                  <MenuTrigger
                    render={
                      <IconButton
                        variant="ghost"
                        size="xs"
                        aria-label={t("common.options")}
                        icon={<Icon icon={MoreHorizontalOutline} />}
                      />
                    }
                  />
                  <MenuContent side="bottom" align="end">
                    <MenuItem
                      icon={<Icon icon={EditOutline} />}
                      label={t("common.actions.edit")}
                      onClick={() => setIsEditing(true)}
                    />
                    <MenuItem
                      variant="danger"
                      icon={<Icon icon={DeleteOutline} />}
                      label={t("common.actions.delete")}
                      onClick={() => setIsAsking(true)}
                    />
                  </MenuContent>
                </Menu>
              )
            }
          />
        }
        footer={
          files.length > 0 &&
          !isEditing && (
            <ul className="flex flex-col gap-1">
              {files.map((file) => (
                <FileRow key={file.id} file={file} href={requestFileHref(request.id, file.id)} />
              ))}
            </ul>
          )
        }
      >
        {isEditing ? (
          <EditComment request={request} comment={comment} change={change} onClose={() => setIsEditing(false)} />
        ) : (
          !isCommentEmpty(html) && (
            <LiteTextEditor
              // It keeps the text that it was given first.
              key={editedAt}
              editable={false}
              id={id}
              initialValue={html}
              workspaceId={currentWorkspace?.id ?? ""}
              workspaceSlug={currentWorkspace?.slug ?? ""}
              containerClassName="p-0!"
              parentClassName="border-none"
              displayConfig={{ fontSize: "small-font" }}
            />
          )
        )}
      </ActivityCommentCard>
      <ConfirmDialog
        isOpen={isAsking}
        isSubmitting={isDeleting}
        title={t(`pz-request-comments:delete.${pz.private ? "note" : "comment"}`)}
        content={t(`pz-request-comments:delete.${files.length > 0 ? "text_files" : "text"}`)}
        primaryButtonText={{ default: t("common.delete"), loading: t("common.deleting") }}
        handleClose={() => setIsAsking(false)}
        handleSubmit={deleteIt}
      />
    </li>
  );
});

type EditProps = Omit<Props, "isLast" | "remove"> & { onClose: () => void };

function EditComment({ request, comment, change, onClose }: EditProps) {
  const { t } = useTranslation();
  const held = comment.pz.files ?? [];
  const editor = useRef<EditorRefApi>(null);
  const [html, setHtml] = useState(comment.comment_html);
  const [files, setFiles] = useState(held);
  const [isSending, setIsSending] = useState(false);
  const [notice, setNotice] = useState("");
  const { sendFiles, sending } = useSendFiles(request.id);

  const save = async () => {
    setIsSending(true);
    setNotice("");
    try {
      await change(comment.id, { body: html, files: await sendFiles(files, setFiles) });
      onClose();
    } catch (refusal) {
      setNotice((refusal as TPzError).message || t("pz-request-comments:not_saved"));
      setIsSending(false);
    }
  };

  return (
    <div className="flex flex-col gap-2">
      <CommentEditor
        request={request}
        id={`edit_comment_${comment.id}`}
        name={t(comment.pz.private ? "pz-request-comments:private_note" : "common.comment")}
        initial={comment.comment_html}
        isPrivate={comment.pz.private}
        files={files}
        onFiles={setFiles}
        held={held}
        editor={editor}
        isEmpty={isCommentEmpty(html) && files.length === 0}
        submitLabel={t("save")}
        canSubmit
        isSending={isSending}
        sending={sending}
        onSend={() => void save()}
        onChange={setHtml}
      />
      {notice && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {notice}
        </p>
      )}
      <div>
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          label={t("common.cancel")}
          disabled={isSending}
          onClick={onClose}
        />
      </div>
    </div>
  );
}
