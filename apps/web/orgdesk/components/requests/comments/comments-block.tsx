// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import type { TRequestDetail } from "../types";
import { CommentBox } from "./comment-box";
import { CommentItem } from "./comment-item";
import { useComments } from "./use-comments";

/** What people said about a request, and the box to say something. */
export function OrgdeskCommentsBlock({ request }: { request: TRequestDetail }) {
  // Nobody else reads a draft. Each request has a box of its own, so nothing goes from one to the next.
  return request.od.submitted_at && <Comments key={request.id} request={request} />;
}

function Comments({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const headingId = useId();
  const { comments, error, retry, countSame, add } = useComments(request.id);

  const list = () => {
    if (comments?.length === 0)
      return <p className="text-body-xs-regular text-tertiary">{t("od-request-comments:empty")}</p>;
    if (comments)
      return (
        <ul>
          {comments.map((comment, index) => (
            <CommentItem key={comment.id} comment={comment} isLast={index === comments.length - 1} />
          ))}
        </ul>
      );
    if (error) return <CouldNotLoad title={t("od-request-comments:could_not_load")} retry={retry} />;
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
      <h2 id={headingId} className="flex items-center gap-2 text-body-sm-semibold text-primary">
        {t("common.comments")}
        {!!comments?.length && <span className="text-body-xs-regular text-tertiary">{comments.length}</span>}
      </h2>
      {list()}
      {request.od.actions.includes("comment") && <CommentBox request={request} countSame={countSame} add={add} />}
    </section>
  );
}
