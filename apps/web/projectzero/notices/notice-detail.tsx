// SPDX-License-Identifier: AGPL-3.0-only

import { useNavigate } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TProjectZeroNotice } from "@plane/types";
import { calculateTimeAgo } from "@plane/utils";
import { Question } from "@/projectzero/automations/questions/question";
import { ProjectZeroRequestEmbed } from "@/projectzero/components/requests/detail/request-panel";

/** The address of what the notice is about. */
const addressOf = (open: TProjectZeroNotice["open"], workspaceSlug: string): string | undefined => {
  // The page of a form is open to people without an account too, so it stands outside.
  if (open?.type === "form") return `/${open.page ?? ""}`;
  const inside = placeOf(open);
  return inside && `/${workspaceSlug}${inside}`;
};

const placeOf = (open: TProjectZeroNotice["open"]): string | undefined => {
  if (open?.type === "settings") return `/settings/${open.page ?? ""}`;
  if (open?.type === "personal_task" || open?.type === "form_answers") return `/${open.page ?? ""}`;
  if (open?.type === "item_view") return `/item-view/${open.number}`;
  if (open?.type === "template_run" && open.id) return `/templates/runs/${open.id}`;
  if (open?.type === "project_report") return `/projects/${open.project}/reports`;
  if (open?.type === "project") return `/projects/${open.id}/issues/`;
  if (open?.type === "import") return `/projects/${open.project}/issues/?import=${open.id}`;
  if (open?.type === "team") return `/teams/${open.id}`;
  return undefined;
};

type Props = { workspaceSlug: string; notice: TProjectZeroNotice; createdAt: string | undefined; onClose: () => void };

/** The whole text of a notice, beside the list. A work item or a request stands here itself instead. */
export function NoticeDetail({ workspaceSlug, notice, createdAt, onClose }: Props) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const address = addressOf(notice.open, workspaceSlug);

  if (notice.open?.type === "request" && notice.open.number)
    return <ProjectZeroRequestEmbed key={notice.open.number} number={notice.open.number} onClose={onClose} />;

  // A phone shows either the list or the notice.
  const back = (
    <div className="md:hidden">
      <Button variant="secondary" size="md" stretch="auto" label={t("common.back")} onClick={onClose} />
    </div>
  );
  if (notice.open?.type === "automation_approval" && notice.open.id)
    return (
      <div className="flex flex-col items-start gap-4 p-6">
        {back}
        <Question key={notice.open.id} id={notice.open.id} />
      </div>
    );

  return (
    <article className="flex max-w-2xl flex-col items-start gap-4 p-6">
      {back}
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
          label={t("pz-notices:open")}
          onClick={() => void navigate(address)}
        />
      )}
    </article>
  );
}
