// SPDX-License-Identifier: AGPL-3.0-only

import { lazy, Suspense, useId, useState } from "react";
import { escape } from "lodash-es";
import { observer } from "mobx-react";
import { Link, useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { ExistingIssuesListModal } from "@/components/core/modals/existing-issues-list-modal";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { stateName } from "@/projectzero/i18n/state-name";
import { requestService } from "@/projectzero/services/request.service";
import { ProjectService } from "@/services/project";
import { useRequestCommand } from "../detail/use-request";
import type { TRequestDetail, TRequestTask } from "../types";

// Plane's work item window also shows requests. Load it here to avoid an import cycle.
const NewWorkItem = lazy(async () => ({
  default: (await import("@/components/issues/issue-modal/modal")).CreateUpdateIssueModal,
}));
const projectService = new ProjectService();

/** The answers as the description of a new task: each question, then its answer line by line. */
const described = ({ pz }: TRequestDetail) =>
  pz.answers
    .flatMap(({ items }) => items)
    .filter(({ display }) => display)
    .map(({ label, display }) =>
      [label, ...String(display).split("\n")]
        .map((line, index) => (index ? `<p>${escape(line)}</p>` : `<p><strong>${escape(line)}</strong></p>`))
        .join("")
    )
    .join("");

/** The tasks of projects that the request led to. Whoever resolves it or manages it adds them or makes new ones. */
export const RequestTasks = observer(function RequestTasks({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const headingId = useId();
  const command = useRequestCommand();
  const { joinedProjectIds } = useProject();
  const { projectsWithCreatePermissions } = useUser();
  const [open, setOpen] = useState<"add" | "new" | null>(null);
  const { id, pz } = request;
  const tasks = pz.tasks ?? [];
  const mayLink = pz.actions.includes("link_tasks");
  if (tasks.length === 0 && !mayLink) return null;

  const creatable = Object.keys(projectsWithCreatePermissions ?? {});
  const linked = new Set(tasks.flatMap(({ task }) => (task ? [task.id] : [])));
  const link = (ids: string[]) => command(() => Promise.all(ids.map((task) => requestService.linkTask(id, task))));

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <h2 id={headingId} className="text-body-sm-semibold text-primary">
        {t("pz-request-tasks:title")}
      </h2>
      {tasks.length > 0 ? (
        <ul className="flex flex-col gap-1">
          {tasks.map((one) => (
            <TaskRow
              key={one.id}
              link={one}
              workspaceSlug={workspaceSlug}
              onRemove={mayLink ? () => void command(() => requestService.unlinkTask(id, one.id)) : undefined}
            />
          ))}
        </ul>
      ) : (
        <p className="text-body-xs-regular text-tertiary">{t("pz-request-tasks:empty")}</p>
      )}
      {mayLink && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          {joinedProjectIds.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-request-tasks:add")}
              onClick={() => setOpen("add")}
            />
          )}
          {creatable.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-request-tasks:new")}
              onClick={() => setOpen("new")}
            />
          )}
          <span className="text-caption-md-regular text-tertiary">{t("pz-request-tasks:who_sees")}</span>
          <ExistingIssuesListModal
            workspaceSlug={workspaceSlug}
            isOpen={open === "add"}
            handleClose={() => setOpen(null)}
            searchParams={{}}
            // In every project of the person, whichever of them the search is asked through.
            workItemSearchServiceCallback={(params) =>
              projectService.projectIssuesSearch(workspaceSlug, joinedProjectIds[0], {
                ...params,
                workspace_search: true,
              })
            }
            shouldHideIssue={(issue) => linked.has(issue.id)}
            handleOnSubmit={(chosen) => link(chosen.map((issue) => issue.id))}
          />
          {open === "new" && (
            <Suspense fallback={null}>
              <NewWorkItem
                isOpen
                storeType={EIssuesStoreType.PROJECT}
                allowedProjectIds={creatable}
                withDraftIssueWrapper={false}
                data={{ name: request.name, description_html: described(request) }}
                onClose={() => setOpen(null)}
                onSubmit={(made) => link([made.id])}
              />
            </Suspense>
          )}
        </div>
      )}
    </section>
  );
});

type RowProps = { link: TRequestTask; workspaceSlug: string; onRemove?: () => void };

function TaskRow({ link: { task }, workspaceSlug, onRemove }: RowProps) {
  const { t } = useTranslation();
  return (
    <li className="flex min-h-8 min-w-0 items-center gap-2 rounded-md border border-subtle bg-surface-1 px-2 py-1 text-body-xs-regular text-primary">
      {task ? (
        <>
          <StateGroupIcon stateGroup={task.state?.group ?? "backlog"} color={task.state?.color} />
          <Link
            to={`/${workspaceSlug}/browse/${task.number}/`}
            className="flex min-w-0 items-center gap-1.5 rounded-xs outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
          >
            <bdi className="shrink-0 text-tertiary">{task.number}</bdi>
            <bdi className="min-w-0 truncate">{task.name}</bdi>
          </Link>
          {task.state && (
            <bdi className="shrink-0 text-caption-md-regular text-tertiary max-sm:hidden">{stateName(task.state)}</bdi>
          )}
          {task.assignees.length > 0 && <ButtonAvatars showTooltip userIds={task.assignees.map(({ id }) => id)} />}
        </>
      ) : (
        <span className="text-tertiary">{t("pz-request-tasks:private_task")}</span>
      )}
      {onRemove && (
        <span className="ms-auto flex shrink-0">
          <IconButton
            variant="ghost"
            size="sm"
            aria-label={
              task ? t("pz-request-tasks:remove", { number: task.number }) : t("pz-request-tasks:remove_private")
            }
            icon={<Icon icon={CloseOutline} />}
            onClick={onRemove}
          />
        </span>
      )}
    </li>
  );
}
