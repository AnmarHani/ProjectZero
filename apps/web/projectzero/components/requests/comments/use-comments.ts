// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { attempt } from "lodash-es";
import useSWR from "swr";
import { isCommentEmpty } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import type { TFileValue } from "@/projectzero/fields/types";
import { chosenFile, forget, isUnsent } from "@/projectzero/fields/uploads";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestCommentService } from "@/projectzero/services/request-comment.service";
import type {
  TCommentContent,
  TNewRequestComment,
  TRequestComment,
} from "@/projectzero/services/request-comment.service";
import { requestFileService } from "@/projectzero/services/request-file.service";
import { UNSENT } from "@/projectzero/unsent";
import { useRefreshRequests } from "../detail/use-request";
import { isLost } from "../files/answer-files";

// The server cleans the HTML, so only the letters can be compared.
const lettersOf = (html: string) =>
  (new DOMParser().parseFromString(html, "text/html").body.textContent ?? "").replace(/\s+/g, "");

/** The comments of a request that the person may read, and how they add one. */
export function useComments(requestId: string) {
  const { data: currentUser } = useUser();
  const refreshRequests = useRefreshRequests();
  const { data, error, mutate } = useSWR<TRequestComment[], TPzError>(
    currentUser ? ["pz-request-comments", currentUser.id, requestId] : null,
    () => requestCommentService.list(requestId)
  );
  const isClosed = error?.code === "not_found";

  /** How many comments the person has here that say the same to the same readers. */
  const countSame = (comment: Pick<TNewRequestComment, "body" | "private">, list = data ?? []) =>
    list.filter(
      ({ actor, pz, comment_html: html }) =>
        actor === currentUser?.id && pz.private === comment.private && lettersOf(html) === lettersOf(comment.body)
    ).length;

  /**
   * Adds one. `before` is `countSame` at the first try; with `isRepeat` it was tried already. An answer can get lost
   * after the comment has arrived, and then it must not be sent again.
   */
  const add = async (comment: TNewRequestComment, before: number, isRepeat: boolean) => {
    const hasArrived = async () => {
      const list = await requestCommentService.list(requestId);
      await mutate(list, { revalidate: false });
      return countSame(comment, list) > before;
    };
    try {
      if (isRepeat && (await hasArrived())) return;
      const added = await requestCommentService.add(requestId, comment);
      await mutate((now = []) => [...now.filter(({ id }) => id !== added.id), added], { revalidate: false });
    } catch (refusal) {
      const hasNoAnswer = ["network", "unknown"].includes((refusal as TPzError).code);
      if (!hasNoAnswer || !(await hasArrived().catch(() => false))) throw refusal;
    } finally {
      // An answer of the requester also moves the request on, and a refusal means that something has changed.
      void refreshRequests();
    }
  };

  /** Changes one of the person's own. */
  const change = async (commentId: string, content: TCommentContent) => {
    const changed = await requestCommentService.change(requestId, commentId, content);
    await mutate((now = []) => now.map((one) => (one.id === commentId ? changed : one)), { revalidate: false });
  };
  const remove = async (commentId: string) => {
    await requestCommentService.remove(requestId, commentId);
    await mutate((now = []) => now.filter(({ id }) => id !== commentId), { revalidate: false });
  };

  return { comments: isClosed ? undefined : data, error, retry: mutate, countSame, add, change, remove };
}

/** Sends the files of a comment, one after the other. */
export function useSendFiles(requestId: string) {
  const [sending, setSending] = useState("");
  /** The IDs of all. `onSent` gets them after each one, so that none is sent twice when a later one fails. */
  const sendFiles = async (files: TFileValue[], onSent: (files: TFileValue[]) => void): Promise<string[]> => {
    let now = files;
    try {
      for (const file of files.filter(isUnsent)) {
        setSending(file.name);
        // oxlint-disable-next-line no-await-in-loop
        const sent = await requestFileService.send(requestId, chosenFile(file)!, { comment: true });
        now = now.map((one) => (one === file ? sent : one));
        onSent(now);
        forget(file);
      }
    } finally {
      setSending("");
    }
    return now.map(({ id }) => id);
  };
  return { sendFiles, sending };
}

type TDraft = {
  html: string;
  files: TFileValue[];
  /** Null: not chosen yet. */
  isPrivate: boolean | null;
  /** It is being sent or was tried: how many comments said the same before. */
  before?: number;
};

const EMPTY: TDraft = { html: "", files: [], isPrivate: null };

/** What is in the box. It outlives the panel, a reload and a session that has run out, until it is sent. */
export function useDraft(requestId: string) {
  const { data: currentUser } = useUser();
  const place = `${UNSENT}comment:${currentUser?.id}:${requestId}`;
  const [kept] = useState<TDraft>(() => {
    const found = attempt(() => JSON.parse(sessionStorage.getItem(place) ?? "{}") as Partial<TDraft>);
    return { ...EMPTY, ...(found instanceof Error ? {} : found) };
  });
  const [draft, setDraft] = useState<TDraft>({ ...kept, files: kept.files.filter((file) => !isLost(file)) });
  const latest = useRef(draft);

  const change = (values: Partial<TDraft>) => {
    latest.current = { ...latest.current, ...values };
    setDraft(latest.current);
    attempt(() =>
      isCommentEmpty(latest.current.html) && latest.current.files.length === 0
        ? sessionStorage.removeItem(place)
        : sessionStorage.setItem(place, JSON.stringify(latest.current))
    );
  };

  /** After `html` was sent. False when the person has gone on writing, and then that stays. */
  const finish = (html: string) => {
    const isSame = latest.current.html === html;
    change({ before: undefined, files: [], ...(isSame && { html: "" }) });
    return isSame;
  };

  /** `hasLost`: the page was loaded again, and that forgets files that were not sent yet. */
  return { draft, change, finish, hasLost: kept.files.some(isLost) };
}
