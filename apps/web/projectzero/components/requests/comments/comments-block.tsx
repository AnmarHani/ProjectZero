// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { sortBy } from "lodash-es";
import useSWR from "swr";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestCommentService } from "@/projectzero/services/request-comment.service";
import type { TActivity, TRequestDetail } from "../types";
import { ActivityLine } from "./activity-line";
import { CommentBox } from "./comment-box";
import { CommentItem } from "./comment-item";
import { useComments } from "./use-comments";

/** What happened to a request and what people said about it, and the box to say something. */
export function ProjectZeroCommentsBlock({ request }: { request: TRequestDetail }) {
  // Nobody else reads a draft. Each request has a box of its own, so nothing goes from one to the next.
  return request.pz.submitted_at && <Comments key={request.id} request={request} />;
}

/** The name of the key makes every command on a request load it again, see `useRefreshRequests`. */
function useActivity(requestId: string) {
  const { data: currentUser } = useUser();
  return useSWR<TActivity[], TPzError>(currentUser ? ["pz-request-activity", currentUser.id, requestId] : null, () =>
    requestCommentService.activity(requestId)
  );
}

function Comments({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const headingId = useId();
  const { comments, error, retry, countSame, add, change, remove } = useComments(request.id);
  const activity = useActivity(request.id);

  const list = () => {
    if (comments && activity.data) {
      const rows = sortBy(
        [
          ...activity.data.map((line) => ({ at: Date.parse(line.at), id: line.id, line, comment: null })),
          ...comments.map((comment) => ({ at: Date.parse(comment.created_at), id: comment.id, line: null, comment })),
        ],
        "at"
      );
      return (
        <ul>
          {rows.map(({ id, line, comment }, index) => {
            const isLast = index === rows.length - 1;
            if (line) return <ActivityLine key={id} requestId={request.id} line={line} isLast={isLast} />;
            return (
              <CommentItem
                key={id}
                request={request}
                comment={comment}
                isLast={isLast}
                change={change}
                remove={remove}
              />
            );
          })}
        </ul>
      );
    }
    if (error || activity.error)
      return (
        <CouldNotLoad
          title={t("pz-request-activity:could_not_load")}
          retry={() => Promise.all([error && retry(), activity.error && activity.mutate()])}
        />
      );
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="20px" width="40%" />
        <Loader.Item height="20px" />
        <Loader.Item height="20px" width="70%" />
      </Loader>
    );
  };

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-4">
      <h2 id={headingId} className="text-body-sm-semibold text-primary">
        {t("pz-request-activity:title")}
      </h2>
      {list()}
      {request.pz.actions.includes("comment") && <CommentBox request={request} countSame={countSame} add={add} />}
    </section>
  );
}
