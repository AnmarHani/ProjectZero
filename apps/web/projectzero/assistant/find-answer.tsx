// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import type { TWorkItemFilterExpression } from "@plane/types";
import { CreateUpdateProjectViewModal } from "@/components/views/modal";
import { CreateUpdateWorkspaceViewModal } from "@/components/workspace/views/modal";
import { useProject } from "@/hooks/store/use-project";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import { ProjectZeroConditionBuilder } from "@/projectzero/components/condition-builder/root";
import { count, isSimple } from "@/projectzero/components/condition-builder/tree";
import { useItemProperties } from "@/projectzero/components/condition-builder/use-item-properties";
import { conditionChips } from "@/projectzero/dashboards/visit-filters";
import { AdvancedChip } from "@/projectzero/filters/advanced-chip";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { IssueService } from "@/services/issue/issue.service";
import { WorkspaceService } from "@/services/workspace.service";
import type { TAnswer } from "./ask";
import { findList, firstMatches } from "./find";

const issues = new IssueService();
const workspaceIssues = new WorkspaceService();

type TList = NonNullable<ReturnType<typeof findList>>;
type Props = { filter: NonNullable<TAnswer["filter"]>; messageId: number };

const Matches = observer(function Matches({
  slug,
  list,
  onOpen,
  messageId,
}: {
  messageId: number;
  slug: string;
  list: TList;
  onOpen: () => void;
}) {
  const { t } = useTranslation();
  const { getProjectById } = useProject();
  const { assistant } = useProjectZero();
  const [matches, setMatches] = useState<ReturnType<typeof firstMatches> | null>();
  const [attempt, setAttempt] = useState(0);
  const {
    project,
    params: { filters, per_page, sub_issue },
  } = list;

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const timer = setTimeout(async () => {
      const params = { filters, per_page, sub_issue };
      try {
        const page = project
          ? await issues.getIssues(slug, project, params, { signal })
          : await workspaceIssues.getViewIssues(slug, params, { signal });
        if (!signal.aborted) {
          const result = firstMatches(page);
          setMatches(result);
          assistant.setFindIds(
            messageId,
            result.rows.map(({ id }) => id)
          );
        }
      } catch {
        if (!signal.aborted) {
          setMatches(null);
          assistant.setFindIds(messageId, []);
        }
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [slug, project, filters, per_page, sub_issue, attempt, assistant, messageId]);

  if (matches === undefined) return <p role="status">{t("pz-assistant:find.loading")}</p>;
  if (!matches)
    return (
      <div role="alert" className="flex flex-wrap items-center gap-2">
        {t("pz-assistant:find.failed")}
        <Button
          size="sm"
          variant="secondary"
          stretch="auto"
          label={t("common.retry")}
          onClick={() => {
            setMatches(undefined);
            setAttempt((previous) => previous + 1);
          }}
        />
      </div>
    );
  return (
    <>
      <p role="status" data-find-count={matches.count} className="text-body-xs-medium text-primary tabular-nums">
        {t("pz-assistant:find.count", { count: matches.count })}
      </p>
      {matches.rows.length > 0 && (
        <ol className="divide-y divide-subtle overflow-hidden rounded-lg border border-subtle">
          {matches.rows.map((item, index) => {
            const projectId = item.project_id ?? project;
            const code = projectId && getProjectById(projectId)?.identifier;
            const content = (
              <>
                <span className="text-caption-md-medium text-secondary tabular-nums">{index + 1}</span>
                {code && (
                  <bdi dir="ltr" className="text-caption-md-medium text-tertiary">
                    {code}-{item.sequence_id}
                  </bdi>
                )}
                <bdi className="min-w-0 flex-1 wrap-anywhere text-primary">{item.name}</bdi>
              </>
            );
            return (
              <li key={item.id} data-find-row={item.id}>
                {projectId ? (
                  <Link
                    href={`/${slug}/projects/${projectId}/issues/${item.id}/`}
                    onClick={onOpen}
                    className="flex min-h-9 items-baseline gap-2 px-2.5 py-2 hover:bg-layer-1-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset max-md:min-h-11"
                  >
                    {content}
                  </Link>
                ) : (
                  <span className="flex gap-2 px-2.5 py-2">{content}</span>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
});

export const FindAnswer = observer(function FindAnswer({ filter, messageId }: Props) {
  const { currentWorkspace } = useWorkspace();
  const { data: user } = useUser();
  const { getProjectById } = useProject();
  const { assistant } = useProjectZero();
  const { t, currentLocale } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const { tree, open, unread } = filter;
  const slug = currentWorkspace?.slug ?? "";
  const list = findList(slug, open, tree);
  const project = list?.project;
  const properties = useItemProperties({ project });
  if (!slug || !user) return null;
  if (!list) return <p role="alert">{t("pz-assistant:find.failed")}</p>;

  const canSave = !project || getProjectById(project)?.issue_views_view;
  const onOpen = () => {
    if (matchMedia("(max-width: 767px)").matches) assistant.close();
  };
  const toggle = () => setEditing((before) => !before);
  const view = { rich_filters: tree as TWorkItemFilterExpression };
  return (
    <section data-find-answer className="flex min-w-0 flex-col gap-2" aria-label={t("pz-assistant:find.results")}>
      <p>{t("pz-assistant:find.about")}</p>
      {unread.length > 0 && (
        <p className="wrap-anywhere text-primary">
          {t("pz-assistant:find.unread", { words: unread.join(currentLocale === "ar" ? "، " : ", ") })}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-1.5">
        {isSimple(tree) ? (
          conditionChips(tree, properties, currentLocale).map((chip) => (
            <button
              key={chip.id}
              type="button"
              aria-expanded={editing}
              onClick={toggle}
              className="min-h-7 cursor-pointer rounded-md border border-subtle bg-layer-1 px-2 py-1 text-start text-body-xs-medium wrap-anywhere text-primary hover:bg-layer-1-hover focus-visible:outline-accent-strong max-md:min-h-10"
            >
              {chip.label}
            </button>
          ))
        ) : (
          <AdvancedChip count={count(tree)} isOpen={editing} onClick={toggle} />
        )}
        <TextButton
          size="md"
          variant="primary"
          label={t(editing ? "pz-assistant:window.done_editing" : "pz-assistant:find.edit")}
          onClick={toggle}
          aria-expanded={editing}
        />
      </div>
      {editing && (
        <div className="min-w-0 rounded-lg border border-subtle bg-layer-1 p-2">
          <ProjectZeroConditionBuilder
            value={tree}
            properties={properties}
            onChange={(next) => assistant.setFindTree(messageId, next)}
            projectId={project}
            maxDepth={3}
          />
        </div>
      )}
      <Matches messageId={messageId} key={user.id + list.href} list={list} slug={slug} onOpen={onOpen} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href={list.href}
          className="py-1 text-body-xs-medium text-link-primary hover:text-link-primary-hover"
          onClick={onOpen}
        >
          {t("pz-assistant:find.open")}
        </Link>
        {canSave && (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-assistant:find.save")}
            onClick={() => setSaving(true)}
          />
        )}
      </div>
      {canSave &&
        saving &&
        (project ? (
          <CreateUpdateProjectViewModal
            isOpen
            workspaceSlug={slug}
            projectId={project}
            preLoadedData={view}
            onClose={() => setSaving(false)}
          />
        ) : (
          <CreateUpdateWorkspaceViewModal isOpen preLoadedData={view} onClose={() => setSaving(false)} />
        ))}
    </section>
  );
});
