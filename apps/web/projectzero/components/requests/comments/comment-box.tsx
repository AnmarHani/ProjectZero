// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useRef, useState } from "react";
import { observer } from "mobx-react";
import { Field } from "@makeplane/propel/components/field";
import { RadioGroup } from "@makeplane/propel/components/radio";
import { RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { RadioGroupOptions } from "@makeplane/propel/elements/radio";
import { LockOutline } from "@makeplane/propel/icons";
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n";
import { isCommentEmpty } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TRequestDetail } from "../types";
import { CommentEditor } from "./comment-editor";
import { useDraft, useSendFiles } from "./use-comments";
import type { useComments } from "./use-comments";

type Props = { request: TRequestDetail } & Pick<ReturnType<typeof useComments>, "countSame" | "add">;

/** The box for a new comment. Whoever may also write private notes chooses who can read the text before it is sent. */
export const CommentBox = observer(function CommentBox({ request, countSame, add }: Props) {
  const { id, pz } = request;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const lineId = useId();
  const box = useRef<HTMLDivElement>(null);
  const choices = useRef<HTMLDivElement>(null);
  const editor = useRef<EditorRefApi>(null);
  const isRunning = useRef(false);
  const { draft, change, finish, hasLost } = useDraft(id);
  const { sendFiles, sending } = useSendFiles(id);
  const [isSending, setIsSending] = useState(false);
  const [isSent, setIsSent] = useState(false);
  const [notice, setNotice] = useState(hasLost ? t("pz-request-files:lost") : "");

  const mayBePrivate = pz.actions.includes("private_note");
  // What was written as a private note never turns into an answer by itself, also not for a person who may no longer
  // write notes here: they choose again.
  const hasChoice = mayBePrivate || draft.isPrivate === true;
  const isPrivate = hasChoice ? (draft.isPrivate && !mayBePrivate ? null : draft.isPrivate) : false;
  const isEmpty = isCommentEmpty(draft.html) && draft.files.length === 0;
  const department = isolated(pz.department.label);

  /** The line about the readers and a notice stand under the box, and a new comment pushes it all down. */
  const showAll = () => void setTimeout(() => box.current?.scrollIntoView({ block: "nearest" }));

  const send = async () => {
    if (isRunning.current) return;
    if (isPrivate === null) return choices.current?.querySelector<HTMLElement>("[role=radio]")?.focus();
    const { html } = draft;
    const before = draft.before ?? countSame({ body: html, private: isPrivate });
    isRunning.current = true;
    setIsSending(true);
    setIsSent(false);
    setNotice("");
    change({ before });
    try {
      const files = await sendFiles(draft.files, (now) => change({ files: now }));
      await add({ body: html, private: isPrivate, files }, before, draft.before !== undefined);
      if (finish(html)) editor.current?.clearEditor();
      setIsSent(true);
    } catch (refusal) {
      setNotice((refusal as TPzError).message || t("pz-request-comments:not_sent"));
    }
    isRunning.current = false;
    setIsSending(false);
    if (!box.current?.contains(document.activeElement)) return;
    editor.current?.focus("end");
    showAll();
  };

  const readers = () => {
    if (!hasChoice) return null;
    if (isPrivate === null) return t("pz-request-comments:choose");
    if (!isPrivate) return t("pz-request-comments:read_by_all");
    return (
      <>
        <LockOutline className="me-1 inline size-3 align-[-0.125em]" aria-hidden="true" />
        {t("pz-request-comments:read_by_resolvers", { department })}
      </>
    );
  };

  const isAwaited =
    pz.status.standard === "waiting_for_requester" &&
    [pz.requester, pz.submitted_by, pz.looked_after_by].some((person) => person && person.id === currentUser?.id);

  return (
    <div ref={box} className="flex flex-col gap-2">
      {isAwaited && (
        <p className="text-body-xs-medium text-primary">{t("pz-request-comments:waiting_for_you", { department })}</p>
      )}
      {hasChoice && (
        <div ref={choices} className="max-md:[&_[data-slot=field-item]]:py-3">
          <Field>
            <RadioGroup<boolean | null>
              density="compact"
              aria-label={t("pz-request-comments:who")}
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
                  label={t("pz-request-comments:private_note")}
                  disabled={!mayBePrivate}
                />
              </RadioGroupOptions>
            </RadioGroup>
          </Field>
        </div>
      )}
      <CommentEditor
        request={request}
        id={`add_comment_${id}`}
        name={t(hasChoice ? "pz-request-comments:comment_or_note" : "issue.comments.placeholder")}
        describedBy={lineId}
        initial={draft.html}
        isPrivate={isPrivate}
        files={draft.files}
        onFiles={(files) => {
          change({ files, before: undefined });
          setIsSent(false);
        }}
        editor={editor}
        isEmpty={isEmpty}
        submitLabel={t(isPrivate ? "pz-request-comments:add_note" : "common.comment")}
        canSubmit={isPrivate !== null}
        isSending={isSending}
        sending={sending}
        onSend={() => void send()}
        onChange={(html) => {
          change({ html, before: undefined });
          setIsSent(false);
        }}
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
        {isSent && t("pz-request-comments:sent")}
      </p>
    </div>
  );
});
