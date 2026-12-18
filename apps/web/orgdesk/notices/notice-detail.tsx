// SPDX-License-Identifier: AGPL-3.0-only

import { useNavigate } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TOrgdeskNotice } from "@plane/types";
import { calculateTimeAgo } from "@plane/utils";
import { OrgdeskRequestEmbed } from "@/orgdesk/components/requests/detail/request-panel";

/** The address of what the notice is about, inside the workspace. */
const addressOf = (open: TOrgdeskNotice["open"]): string | undefined => {
  if (open?.type === "settings") return `/settings/${open.page ?? ""}`;
  if (open?.type === "personal_task") return `/${open.page ?? ""}`;
  if (open?.type === "item_view") return `/item-view/${open.number}`;
  if (open?.type === "team") return `/teams/${open.id}`;
  return undefined;
};

type Props = { workspaceSlug: string; notice: TOrgdeskNotice; createdAt: string | undefined; onClose: () => void };

/** The whole text of a notice, beside the list. A work item or a request stands here itself instead. */
export function NoticeDetail({ workspaceSlug, notice, createdAt, onClose }: Props) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const address = addressOf(notice.open);

  if (notice.open?.type === "request" && notice.open.number)
    return <OrgdeskRequestEmbed key={notice.open.number} number={notice.open.number} onClose={onClose} />;

  return (
    <article className="flex max-w-2xl flex-col items-start gap-4 p-6">
      {/* A phone shows either the list or the notice. */}
      <div className="md:hidden">
        <Button variant="secondary" size="md" stretch="auto" label={t("common.back")} onClick={onClose} />
      </div>
      <div className="flex flex-col gap-1">
        <h2 className="text-h5-medium text-primary">{notice.title}</h2>
        {createdAt && <p className="text-caption-sm-regular text-tertiary">{calculateTimeAgo(createdAt)}</p>}
      </div>
      <p className="text-body-sm-regular whitespace-pre-line text-primary">{notice.text}</p>
      {address && (
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("od-notices:open")}
          onClick={() => void navigate(`/${workspaceSlug}${address}`)}
        />
      )}
    </article>
  );
}
