// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useState } from "react";
import { observer } from "mobx-react";
import useSWRInfinite from "swr/infinite";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import useDebounce from "@/hooks/use-debounce";
import { templateService } from "@/projectzero/services/template.service";
import type { TTemplateList } from "@/projectzero/services/template.service";
import { useAccess } from "@/projectzero/store/use-access";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { availableTemplate, destination } from "@/projectzero/templates/assistant";
import type { TemplateHints } from "@/projectzero/templates/assistant";
import { NewTemplateDialog } from "@/projectzero/templates/new-template-dialog";
import { UseTemplateDialog } from "@/projectzero/templates/use-dialog";

type Props = TemplateHints & {
  action: "new" | "use";
  name?: string | null;
  projectId?: string | null;
};

export const TemplateAnswer = observer(function TemplateAnswer(props: Props) {
  const { t } = useTranslation();
  const { me, can, isLoading } = useAccess();
  const { workspaceProjectIds, getProjectById } = useProject();
  const ids = (workspaceProjectIds ?? []).filter(
    (project) => can("project.read", { project }) && can("project.items.write", { project })
  );
  if (isLoading || !workspaceProjectIds) return <p role="status">{t("pz-templates:use.reading")}</p>;
  if (!me || !ids.length) return <p role="status">{t("pz-templates:assistant.no_project")}</p>;

  return (
    <div
      data-template-answer={props.action}
      role="group"
      aria-label={t("pz-templates:title")}
      onKeyDown={(event) => {
        // Escape in a portaled dialog or selector must leave the surrounding assistant open.
        if (event.key === "Escape" && !event.currentTarget.contains(event.target as Node)) event.stopPropagation();
      }}
      className="flex min-w-0 flex-col gap-3 rounded-lg border border-subtle p-3"
    >
      {props.action === "new" ? (
        <Draft key={me.id} name={props.name ?? ""} />
      ) : (
        <Choose
          key={me.id}
          {...props}
          actor={me.id}
          projects={ids.map((value) => {
            const project = getProjectById(value);
            return { value, label: [project?.name, project?.identifier].filter(Boolean).join(" · ") };
          })}
        />
      )}
    </div>
  );
});

function Draft({ name }: { name: string }) {
  const { t } = useTranslation();
  const { assistant } = useProjectZero();
  const [open, setOpen] = useState(false);
  return (
    <>
      <p role="status">{t("pz-templates:assistant.draft")}</p>
      <Button
        stretch="auto"
        variant="primary"
        size="md"
        label={t("pz-templates:new.title")}
        onClick={() => setOpen(true)}
      />
      {open && (
        <NewTemplateDialog
          assistant={{
            name,
            onCreated: () => {
              setOpen(false);
              assistant.close();
            },
          }}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}

type ChoiceProps = Props & { actor: string; projects: { value: string; label: string }[] };

function Choose({ name, title, values, actor, projects, projectId }: ChoiceProps) {
  const { t, currentLocale } = useTranslation();
  const [search, setSearch] = useState(name ?? "");
  const [target, setTarget] = useState(() =>
    destination(
      projects.map((p) => p.value),
      projectId
    )
  );
  const [selected, setSelected] = useState<string | null>(null);
  const project = projects.find(({ value }) => value === target);
  const query = useDebounce(search.trim(), 250);
  const id = useId();
  const getKey = (_page: number, previous: TTemplateList | null) => {
    if (previous && !previous.next_cursor) return null;
    return [
      "pz-assistant-templates",
      id,
      actor,
      currentLocale,
      { kind: "work_item", q: query, project: project?.value, cursor: previous?.next_cursor },
    ] as const;
  };
  const { data, error, isValidating, mutate, setSize } = useSWRInfinite<TTemplateList, Error, typeof getKey>(
    getKey,
    ([, , , , params]) => templateService.list(params),
    { revalidateFirstPage: false, shouldRetryOnError: false }
  );
  const loading = query !== search.trim() || (!data && !error);
  const templates = loading || error ? [] : (data?.flatMap((page) => page.results.filter(availableTemplate)) ?? []);
  const review = templates.find(({ id: key }) => key === selected);
  const more = !!data?.at(-1)?.next_cursor;

  return (
    <>
      <SelectField
        size="lg"
        label={t("pz-templates:use.project")}
        placeholder={t("pz-templates:use.choose_project")}
        options={projects}
        value={project?.value ?? null}
        onValueChange={(value) => {
          setSelected(null);
          setTarget(value || null);
        }}
      />
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        dir="auto"
        label={t("pz-templates:search")}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      {error ? (
        <div role="alert" className="flex flex-col gap-2">
          <p>{t("pz-templates:could_not_load")}</p>
          <Button
            stretch="auto"
            variant="secondary"
            size="md"
            label={t("common.retry")}
            onClick={() => void mutate()}
          />
        </div>
      ) : (
        <p role="status" className="text-body-sm-regular text-secondary">
          {loading
            ? t("pz-templates:use.reading")
            : !templates.length && !more
              ? t(query ? "pz-templates:none_found" : "pz-templates:assistant.empty")
              : t(project ? "pz-templates:assistant.choose" : "pz-templates:use.pick_project")}
        </p>
      )}
      {!!templates.length && (
        <ul className="flex max-h-52 flex-col gap-1 overflow-y-auto">
          {templates.map((template) => (
            <li key={template.id}>
              <button
                type="button"
                className="flex w-full flex-col gap-0.5 rounded-md bg-layer-1 p-2 text-start hover:bg-layer-2 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent-strong disabled:opacity-60"
                disabled={!project}
                onClick={() => setSelected(template.id)}
              >
                <bdi className="text-body-sm-medium wrap-anywhere text-primary">{template.name.label}</bdi>
                <span className="text-caption-md-regular wrap-anywhere text-secondary">
                  <bdi>
                    {template.example
                      ? t("pz-templates:example")
                      : template.owner?.display_name || t("pz-templates:left")}
                  </bdi>
                  {" · "}
                  {t("pz-templates:from.items", { count: template.counts.items ?? 0 })}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {more && !loading && !error && (
        <Button
          stretch="auto"
          size="md"
          variant="secondary"
          label={t("pz-templates:more_templates")}
          loading={isValidating}
          onClick={() => void setSize((size) => size + 1)}
        />
      )}
      {review && project && (
        <UseTemplateDialog
          template={review}
          projectId={project.value}
          assistant={{ title, values, projectName: project.label }}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  );
}
