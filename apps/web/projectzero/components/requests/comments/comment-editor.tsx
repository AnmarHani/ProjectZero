// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { observer } from "mobx-react";
import { CommentBox as PlaneCommentBox } from "@plane/blocks/comment-box";
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { IssueCommentToolbar, LiteTextEditor } from "@/components/editor/lite-text";
import { useMember } from "@/hooks/store/use-member";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { AddFiles } from "@/projectzero/fields/add-files";
import { FileRow } from "@/projectzero/fields/file-row";
import type { TFileValue } from "@/projectzero/fields/types";
import { NO_LIMITS, choose, forget, isUnsent } from "@/projectzero/fields/uploads";
import { isolated } from "@/projectzero/i18n/label";
import { requestCommentService } from "@/projectzero/services/request-comment.service";
import { requestFileService } from "@/projectzero/services/request-file.service";
import type { TRequestDetail } from "../types";

type Props = {
  request: TRequestDetail;
  /** Of the editor. */
  id: string;
  /** What the text is, for a screen reader and while it is empty. */
  name: string;
  /** The ID of the line about it. */
  describedBy?: string;
  initial: string;
  /** Decides who can be mentioned. While that is open, only those who may read either. */
  isPrivate: boolean | null;
  files: TFileValue[];
  onFiles: (files: TFileValue[]) => void;
  /** Files that the comment holds already may be taken off, but they are deleted only with the change. */
  held?: TFileValue[];
  editor: RefObject<EditorRefApi | null>;
  isEmpty: boolean;
  submitLabel: string;
  canSubmit: boolean;
  isSending: boolean;
  /** The name of the file that is on its way. */
  sending?: string;
  onSend: () => void;
  onChange: (html: string) => void;
};

/** Plane's comment box with files beside the text, for a new comment and for one that is changed. */
export const CommentEditor = observer(function CommentEditor(props: Props) {
  const { request, id, name, describedBy, initial, isPrivate, files, onFiles, held = [], editor } = props;
  const { isEmpty, submitLabel, canSubmit, isSending, sending, onSend, onChange } = props;
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { getUserDetails } = useMember();
  const box = useRef<HTMLDivElement>(null);
  const [isReady, setIsReady] = useState(false);
  const [problem, setProblem] = useState("");
  const { files: onRequest = [], file_limits: limits = NO_LIMITS } = request.pz;

  // The editor keeps what it was given first, so it asks here for what is true now.
  const send = () => void (isReady && !isEmpty && !isSending && onSend());
  const latest = useRef({ send, name, isPrivate });
  useEffect(() => {
    latest.current = { send, name, isPrivate };
  });

  // After every render: the editor drops the role from its text when it gets its options again.
  useEffect(() => {
    const text = box.current?.querySelector("[contenteditable=true]");
    text?.setAttribute("role", "textbox");
    text?.setAttribute("aria-label", name);
    text?.setAttribute("aria-multiline", "true");
    if (describedBy) text?.setAttribute("aria-describedby", describedBy);
  });

  const remove = (file: TFileValue) => {
    setProblem("");
    onFiles(files.filter((one) => one.id !== file.id));
    if (isUnsent(file)) forget(file);
    // One that was sent for this comment and is in none. It would be deleted anyway after a while.
    else if (held.every(({ id: heldId }) => heldId !== file.id))
      void requestFileService.remove(request.id, file.id).catch(() => undefined);
  };

  return (
    <div ref={box} className="flex min-w-0 flex-col gap-2">
      <PlaneCommentBox
        className={cn(isPrivate && "bg-accent-subtle focus-within:bg-accent-subtle hover:bg-accent-subtle")}
        submitLabel={submitLabel}
        onSubmit={send}
        canSubmit={canSubmit && !isEmpty && isReady}
        isSubmitting={isSending}
        toolbar={
          <div className="flex min-w-0 items-center">
            <AddFiles
              isSmall
              limits={limits}
              room={limits.most - onRequest.length - files.length}
              onAdd={(added) => onFiles([...files, ...added.map(choose)])}
              onProblem={setProblem}
              disabled={isSending}
            />
            <div className="min-w-0 flex-1">
              <IssueCommentToolbar
                executeCommand={(item) => {
                  // @ts-expect-error as in Plane's comment box
                  editor.current?.executeMenuItemCommand({ itemKey: item.itemKey, ...item.extraProps });
                }}
                handleSubmit={send}
                isCommentEmpty={isEmpty}
                isSubmitting={isSending}
                showAccessSpecifier={false}
                showSubmitButton={false}
                hasImages={false}
                editorRef={isReady ? editor.current : null}
              />
            </div>
          </div>
        }
        editor={
          <LiteTextEditor
            editable
            ref={editor}
            id={id}
            initialValue={initial || "<p></p>"}
            workspaceId={currentWorkspace?.id ?? ""}
            workspaceSlug={currentWorkspace?.slug ?? ""}
            // Files stand beside the text.
            disabledExtensions={["image"]}
            uploadFile={async () => ""}
            duplicateFile={async () => ""}
            searchMentionCallback={async ({ query }) => {
              const people = await requestCommentService.mentions(
                request.id,
                query,
                latest.current.isPrivate !== false
              );
              return {
                user_mention: people.map(({ id: personId, display_name }) => ({
                  member__id: personId,
                  member__display_name: display_name,
                  member__avatar_url: getUserDetails(personId)?.avatar_url ?? "",
                })),
              };
            }}
            placeholder={() => latest.current.name}
            // With it, the Tab key leaves the text.
            tabIndex={-1}
            handleEditorReady={setIsReady}
            onChange={(_json, html) => onChange(html)}
            onEnterKeyPress={() => latest.current.send()}
            editorProps={{
              handleKeyDown: (_view, { key, ctrlKey, metaKey, isComposing }) => {
                const isSend = key === "Enter" && (ctrlKey || metaKey) && !isComposing;
                if (isSend) latest.current.send();
                return isSend;
              },
            }}
            variant="none"
            containerClassName="min-h-min max-h-[200px] overflow-y-auto overscroll-contain"
            parentClassName="w-full rounded-none border-0 p-0"
            displayConfig={{ fontSize: "small-font" }}
          />
        }
      />
      {files.length > 0 && (
        <ul className="flex flex-col gap-1">
          {files.map((file) => (
            <FileRow key={file.id} file={file} onRemove={() => remove(file)} disabled={isSending} />
          ))}
        </ul>
      )}
      {sending && (
        <p role="status" className="text-body-xs-regular text-secondary">
          {t("pz-request-files:sending", { name: isolated(sending) })}
        </p>
      )}
      {problem && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {problem}
        </p>
      )}
    </div>
  );
});
