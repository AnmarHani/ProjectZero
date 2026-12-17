// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssueComment } from "@plane/types";
import { OdApiService } from "./od-api.service";

/** In the shape of Plane's comments. What only a request has is under `od`. */
export type TRequestComment = Pick<TIssueComment, "id" | "comment_html" | "comment_stripped" | "actor"> &
  Pick<TIssueComment, "access" | "created_at" | "updated_at" | "issue" | "project"> & {
    actor_detail: { id: string; display_name: string; avatar_url: string | null } | null;
    od: { private: boolean };
  };

/** `body` is HTML from Plane's editor. `private` has no default: whoever writes it has to choose. */
export type TNewRequestComment = { body: string; private: boolean };

class RequestCommentService extends OdApiService {
  /** Those that the reader may read, the oldest first. */
  list = async (requestId: string) =>
    (await this.call<{ results: TRequestComment[] }>("get", `/requests/${requestId}/comments/`)).results;
  add = (requestId: string, comment: TNewRequestComment) =>
    this.call<TRequestComment>("post", `/requests/${requestId}/comments/`, comment);
}

export const requestCommentService = new RequestCommentService();
