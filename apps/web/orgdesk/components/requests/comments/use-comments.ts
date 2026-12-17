// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { attempt } from "lodash-es";
import useSWR from "swr";
import { isCommentEmpty } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { requestCommentService } from "@/orgdesk/services/request-comment.service";
import type { TNewRequestComment, TRequestComment } from "@/orgdesk/services/request-comment.service";
import { UNSENT } from "@/orgdesk/unsent";
import { useRefreshRequests } from "../detail/use-request";

// The server cleans the HTML, so only the letters can be compared.
const lettersOf = (html: string) =>
  (new DOMParser().parseFromString(html, "text/html").body.textContent ?? "").replace(/\s+/g, "");

/** The comments of a request that the person may read, and how they add one. */
export function useComments(requestId: string) {
  const { data: currentUser } = useUser();
  const refreshRequests = useRefreshRequests();
  const { data, error, mutate } = useSWR<TRequestComment[], TOdError>(
    currentUser ? ["od-request-comments", currentUser.id, requestId] : null,
    () => requestCommentService.list(requestId)
  );
  const isClosed = error?.code === "not_found";

  /** How many comments the person has here that say the same to the same readers. */
  const countSame = (comment: TNewRequestComment, list = data ?? []) =>
    list.filter(
      ({ actor, od, comment_html: html }) =>
        actor === currentUser?.id && od.private === comment.private && lettersOf(html) === lettersOf(comment.body)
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
      const hasNoAnswer = ["network", "unknown"].includes((refusal as TOdError).code);
      if (!hasNoAnswer || !(await hasArrived().catch(() => false))) throw refusal;
    } finally {
      // An answer of the requester also moves the request on, and a refusal means that something has changed.
      void refreshRequests();
    }
  };

  return { comments: isClosed ? undefined : data, error, retry: mutate, countSame, add };
}

type TDraft = {
  html: string;
  /** Null: not chosen yet. */
  isPrivate: boolean | null;
  /** It is being sent or was tried: how many comments said the same before. */
  before?: number;
};

const EMPTY: TDraft = { html: "", isPrivate: null };

/** What is in the box. It outlives the panel, a reload and a session that has run out, until it is sent. */
export function useDraft(requestId: string) {
  const { data: currentUser } = useUser();
  const place = `${UNSENT}comment:${currentUser?.id}:${requestId}`;
  const [draft, setDraft] = useState<TDraft>(() => {
    const kept = attempt(() => JSON.parse(sessionStorage.getItem(place) ?? "{}") as Partial<TDraft>);
    return { ...EMPTY, ...(kept instanceof Error ? {} : kept) };
  });
  const latest = useRef(draft);

  const change = (values: Partial<TDraft>) => {
    latest.current = { ...latest.current, ...values };
    setDraft(latest.current);
    attempt(() =>
      isCommentEmpty(latest.current.html)
        ? sessionStorage.removeItem(place)
        : sessionStorage.setItem(place, JSON.stringify(latest.current))
    );
  };

  /** After `html` was sent. False when the person has gone on writing, and then that stays. */
  const finish = (html: string) => {
    const isSame = latest.current.html === html;
    change({ before: undefined, ...(isSame && { html: "" }) });
    return isSame;
  };

  return { draft, change, finish };
}
