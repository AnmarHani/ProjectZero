// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssueComment } from "@plane/types";
import type { TActivity, TPerson } from "@/projectzero/components/requests/types";
import type { TFileValue } from "@/projectzero/fields/types";
import { PzApiService } from "./pz-api.service";

/** In the shape of Plane's comments. What only a request has is under `pz`. */
export type TRequestComment = Pick<TIssueComment, "id" | "comment_html" | "comment_stripped" | "actor"> &
  Pick<TIssueComment, "access" | "created_at" | "updated_at" | "issue" | "project"> & {
    actor_detail: { id: string; display_name: string; avatar_url: string | null } | null;
    edited_at?: string | null;
    pz: {
      private: boolean;
      files?: TFileValue[];
      /** Until then the reader may change or delete it, who wrote it. */
      changeable_until?: string | null;
    };
  };

/** `body` is HTML from Plane's editor, and `files` are the IDs of all its files. */
export type TCommentContent = { body: string; files: string[] };
/** `private` has no default: whoever writes it has to choose. */
export type TNewRequestComment = TCommentContent & { private: boolean };

class RequestCommentService extends PzApiService {
  /** Those that the reader may read, the oldest first. */
  list = async (requestId: string) =>
    (await this.call<{ results: TRequestComment[] }>("get", `/requests/${requestId}/comments/`)).results;
  add = (requestId: string, comment: TNewRequestComment) =>
    this.call<TRequestComment>("post", `/requests/${requestId}/comments/`, comment);
  change = (requestId: string, commentId: string, content: TCommentContent) =>
    this.call<TRequestComment>("patch", `/requests/${requestId}/comments/${commentId}/`, content);
  remove = (requestId: string, commentId: string) =>
    this.call<void>("delete", `/requests/${requestId}/comments/${commentId}/`);
  /** Whom a comment can name: only those who will read it. */
  mentions = async (requestId: string, q: string, isPrivate: boolean) => {
    const params = { q, private: isPrivate };
    return (await this.call<{ results: TPerson[] }>("get", `/requests/${requestId}/mentions/`, undefined, { params }))
      .results;
  };
  /** What happened, the oldest first. */
  activity = async (requestId: string) =>
    (await this.call<{ results: TActivity[] }>("get", `/requests/${requestId}/activity/`)).results;
}

export const requestCommentService = new RequestCommentService();
