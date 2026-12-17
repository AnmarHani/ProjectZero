// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useId, useRef, useState } from "react";
import { observer } from "mobx-react";
import { Field } from "@makeplane/propel/components/field";
import { RadioGroup } from "@makeplane/propel/components/radio";
import { RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { RadioGroupOptions } from "@makeplane/propel/elements/radio";
import { LockOutline } from "@makeplane/propel/icons";
import { CommentBox as PlaneCommentBox } from "@plane/blocks/comment-box";
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n";
import { cn, isCommentEmpty } from "@plane/utils";
import { IssueCommentToolbar, LiteTextEditor } from "@/components/editor/lite-text";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TRequestDetail } from "../types";
import { useDraft } from "./use-comments";
import type { useComments } from "./use-comments";

type Props = { request: TRequestDetail } & Pick<ReturnType<typeof useComments>, "countSame" | "add">;

/** Plane's comment box. Whoever may also write private notes chooses who can read the text before it is sent. */
export const CommentBox = observer(function CommentBox({ request: { id, od }, countSame, add }: Props) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { currentWorkspace } = useWorkspace();
  const lineId = useId();
  const box = useRef<HTMLDivElement>(null);
  const choices = useRef<HTMLDivElement>(null);
  const editor = useRef<EditorRefApi>(null);
  const isRunning = useRef(false);
  const { draft, change, finish } = useDraft(id);
  const [isReady, setIsReady] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isSent, setIsSent] = useState(false);
  const [notice, setNotice] = useState("");

  const mayBePrivate = od.actions.includes("private_note");
  // What was written as a private note never turns into an answer by itself, also not for a person who may no longer
  // write notes here: they choose again.
  const hasChoice = mayBePrivate || draft.isPrivate === true;
  const isPrivate = hasChoice ? (draft.isPrivate && !mayBePrivate ? null : draft.isPrivate) : false;
  const isEmpty = isCommentEmpty(draft.html);
  const department = `\u2068${od.department.label}\u2069`;
  const name = t(hasChoice ? "od-request-comments:comment_or_note" : "issue.comments.placeholder");

  /** The line about the readers and a notice stand under the box, and a new comment pushes it all down. */
  const showAll = () => void setTimeout(() => box.current?.scrollIntoView({ block: "nearest" }));

  const send = async () => {
    if (isEmpty || !isReady || isRunning.current) return;
    if (isPrivate === null) return choices.current?.querySelector<HTMLElement>("[role=radio]")?.focus();
    const comment = { body: draft.html, private: isPrivate };
    const before = draft.before ?? countSame(comment);
    isRunning.current = true;
    setIsSending(true);
    setIsSent(false);
    setNotice("");
    change({ before });
    try {
      await add(comment, before, draft.before !== undefined);
      if (finish(comment.body)) editor.current?.clearEditor();
      setIsSent(true);
    } catch (refusal) {
      setNotice((refusal as TOdError).message || t("od-request-comments:not_sent"));
    }
    isRunning.current = false;
    setIsSending(false);
    if (!box.current?.contains(document.activeElement)) return;
    editor.current?.focus("end");
    showAll();
  };

  // The editor keeps what it was given first, so it asks here for what is true now.
  const latest = useRef({ send, name });
  useEffect(() => {
    latest.current = { send, name };
  });

  // After every render: the editor drops the role from its text when it gets its options again.
  useEffect(() => {
    const text = box.current?.querySelector("[contenteditable=true]");
    text?.setAttribute("role", "textbox");
    text?.setAttribute("aria-label", name);
    text?.setAttribute("aria-multiline", "true");
    text?.setAttribute("aria-describedby", lineId);
  });

  const readers = () => {
    if (!hasChoice) return null;
    if (isPrivate === null) return t("od-request-comments:choose");
    if (!isPrivate) return t("od-request-comments:read_by_all");
    return (
      <>
        <LockOutline className="me-1 inline size-3 align-[-0.125em]" aria-hidden="true" />
        {t("od-request-comments:read_by_resolvers", { department })}
      </>
    );
  };

  const isAwaited =
    od.status.standard === "waiting_for_requester" && [od.requester?.id, od.submitted_by?.id].includes(currentUser?.id);

  return (
    <div ref={box} className="flex flex-col gap-2">
      {isAwaited && (
        <p className="text-body-xs-medium text-primary">{t("od-request-comments:waiting_for_you", { department })}</p>
      )}
      {hasChoice && (
        <div ref={choices} className="max-md:[&_[data-slot=field-item]]:py-3">
          <Field>
            <RadioGroup<boolean | null>
              density="compact"
              aria-label={t("od-request-comments:who")}
              value={isPrivate}
              onValueChange={(next) => {
                change({ isPrivate: next, before: undefined });
                setNotice("");
                showAll();
              }}
              disabled={isSending}
            >
              <RadioGroupOptions density="compact" orientation="horizontal">
                <RadioGroupFieldOption size="md" value={false} label={t("common.comment")} />
                <RadioGroupFieldOption
                  size="md"
                  value={true}
                  label={t("od-request-comments:private_note")}
                  disabled={!mayBePrivate}
                />
              </RadioGroupOptions>
            </RadioGroup>
          </Field>
        </div>
      )}
      <PlaneCommentBox
        className={cn(isPrivate && "bg-accent-subtle focus-within:bg-accent-subtle hover:bg-accent-subtle")}
        submitLabel={t(isPrivate ? "od-request-comments:add_note" : "common.comment")}
        onSubmit={() => void send()}
        canSubmit={!isEmpty && isReady && isPrivate !== null}
        isSubmitting={isSending}
        toolbar={
          <IssueCommentToolbar
            executeCommand={(item) => {
              // @ts-expect-error as in Plane's comment box
              editor.current?.executeMenuItemCommand({ itemKey: item.itemKey, ...item.extraProps });
            }}
            handleSubmit={() => void send()}
            isCommentEmpty={isEmpty}
            isSubmitting={isSending}
            showAccessSpecifier={false}
            showSubmitButton={false}
            hasImages={false}
            editorRef={isReady ? editor.current : null}
          />
        }
        editor={
          <LiteTextEditor
            editable
            ref={editor}
            id={`add_comment_${id}`}
            initialValue={draft.html || "<p></p>"}
            workspaceId={currentWorkspace?.id ?? ""}
            workspaceSlug={currentWorkspace?.slug ?? ""}
            // Files and mentions come later.
            disabledExtensions={["image", "mention"]}
            uploadFile={async () => ""}
            duplicateFile={async () => ""}
            placeholder={() => latest.current.name}
            // With it, the Tab key leaves the text.
            tabIndex={-1}
            handleEditorReady={setIsReady}
            onChange={(_json, html) => {
              change({ html, before: undefined });
              setIsSent(false);
            }}
            onEnterKeyPress={() => void latest.current.send()}
            editorProps={{
              handleKeyDown: (_view, { key, ctrlKey, metaKey, isComposing }) => {
                const isSend = key === "Enter" && (ctrlKey || metaKey) && !isComposing;
                if (isSend) void latest.current.send();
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
      {notice && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {notice}
        </p>
      )}
      <p id={lineId} aria-live="polite" className="text-body-xs-regular text-secondary empty:hidden">
        {readers()}
      </p>
      <p role="status" className="sr-only">
        {isSent && t("od-request-comments:sent")}
      </p>
    </div>
  );
});
