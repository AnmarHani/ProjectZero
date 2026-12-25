// SPDX-License-Identifier: AGPL-3.0-only

import type { TApprovalRow, TDecision, TRequestPage, TRequestRow } from "@/projectzero/components/requests/types";
import { PzApiService } from "./pz-api.service";
import type { TSentRequest } from "./portal.service";

type TAnswer = Pick<TDecision, "decision" | "comment">;

class ApprovalService extends PzApiService {
  private page = (decided: 0 | 1, cursor: string) =>
    this.call<TRequestPage<TApprovalRow>>(
      "get",
      `/me/approvals/?decided=${decided}&per_page=100&cursor=${encodeURIComponent(cursor)}`
    );

  /** What waits for the person's decision, the longest wait first. */
  waiting = (cursor = "0") => this.page(0, cursor);
  /** What the person decided, the newest first. */
  decided = (cursor = "0") => this.page(1, cursor);
  decide = (assignmentId: string, answer: TAnswer) =>
    this.call<{ request: TRequestRow; recorded: Pick<TDecision, "decision" | "at"> }>(
      "post",
      `/approvals/${assignmentId}/decide/`,
      answer
    );
  /** After it was sent back. The same `key` sends it once, as in `portalService.submit`. */
  resubmit = (requestId: string, key: string) =>
    this.call<TSentRequest>("post", `/requests/${requestId}/resubmit/`, undefined, {
      headers: { "Idempotency-Key": key },
    });
}

export const approvalService = new ApprovalService();
