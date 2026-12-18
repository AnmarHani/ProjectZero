// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback } from "react";
import { useFormContext } from "react-hook-form";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { DialogActions, DialogBody, DialogMain } from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronDownOutline, CloseOutline, TemplatesOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { LeaveButton } from "@/orgdesk/components/requests/new-request/leave";
import type { TNewWork } from "@/orgdesk/components/requests/new-request/use-new-work";
import { useTree } from "@/orgdesk/places/use-tree";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TTemplate, TTemplateKind } from "@/orgdesk/services/template.service";
import { GROUPS, groupOf, placeAt, placeOf } from "./groups";
import type { TGroup } from "./groups";
import { ReadNotice, UseTemplatePanel } from "./use-dialog";
import { useAfterRun } from "./use-after-run";

type ChipProps = {
  kind: TTemplateKind;
  /** The project it is used in, which also puts first the templates shared with it. */
  projectId: string | null;
  /** Where a new project will be, for a Project template. */
  where?: { department?: string | null; folder?: string | null };
  template: TTemplate | null;
  onChoose: (template: TTemplate | null) => void;
  disabled?: boolean;
};

/**
 * "From template" in one of Plane's New windows: the templates of its kind that one may use, grouped by where they are
 * shared. Without any, there is no chip. With one chosen, it names the template and can be removed.
 */
export const TemplateChip = observer(function TemplateChip(props: ChipProps) {
  const { kind, projectId, where, template, onChoose, disabled = false } = props;
  const { t } = useTranslation();
  const { tree } = useTree();
  const forProject = kind === "project" ? null : projectId;
  const { data, error, mutate } = useSWR(
    kind === "project" || projectId ? ["od-templates-for", kind, forProject] : null,
    () => templateService.list({ kind, project: forProject })
  );
  const place = where ? placeAt(tree, where.department, where.folder) : placeOf(tree, projectId);

  const usable = (data?.results ?? []).filter((each) => each.can.use && each.version);
  const options = sortBy(usable, (each) => GROUPS.indexOf(groupOf(each, forProject, place)));
  if (!template && !error && options.length === 0) return null;

  const groupName = (group: TGroup) => {
    if (group === "department") return place.folder?.label ?? place.department?.label ?? "";
    if (group === "here" || group === "organization") return t(`od-templates:from.${group}`);
    return t(`od-templates:tabs.${group}`);
  };
  const about = (option: TTemplate) => {
    if (option.description.label) return option.description.label;
    if (option.kind === "work_item") return t("od-templates:from.items", { count: option.counts.items ?? 0 });
    return t("od-templates:use.counts", {
      items: option.counts.items ?? 0,
      cycles: option.counts.cycles ?? 0,
      modules: option.counts.modules ?? 0,
    });
  };

  return (
    <div className="flex min-w-0 items-center">
      <Select<TTemplate>
        getValues={() => options}
        value={options.find((each) => each.id === template?.id) ?? null}
        onChange={(id) => onChoose(options.find((each) => each.id === id) ?? null)}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.name.label}
        getOptionSearchText={(option) => `${option.name.label} ${option.description.label}`}
        getOptionDescription={about}
        getOptionIcon={() => <TemplatesOutline className="size-4 shrink-0" aria-hidden="true" />}
        getOptionGroup={(option) => groupName(groupOf(option, forProject, place))}
        placeholder={t("od-templates:from.choose")}
        searchPlaceholder={t("od-templates:search")}
        emptyMessage={() => t("od-templates:none_found")}
        footer={
          error && !data ? (
            <div role="alert" className="flex items-center justify-between gap-2 px-3 py-2">
              <span className="text-caption-md-regular text-tertiary">{t("od-templates:could_not_load")}</span>
              <Button
                variant="secondary"
                size="xs"
                stretch="auto"
                label={t("common.retry")}
                onClick={() => void mutate()}
              />
            </div>
          ) : undefined
        }
        pinSelected={false}
        disabled={disabled}
      >
        <Select.Trigger variant="pill-md" disabled={disabled}>
          <TemplatesOutline className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0 grow truncate text-start">
            {template ? t("od-templates:from.chosen", { name: template.name.label }) : t("od-templates:from.choose")}
          </span>
          <ChevronDownOutline className="size-2.5 shrink-0 text-placeholder" aria-hidden="true" />
        </Select.Trigger>
      </Select>
      {template && !disabled && (
        <IconButton
          variant="ghost"
          size="xs"
          aria-label={t("od-templates:from.remove", { name: template.name.label })}
          icon={<Icon icon={CloseOutline} />}
          onClick={() => onChoose(null)}
        />
      )}
    </div>
  );
});

/** The chip in Plane's New work item window, beside the project chip, for a new work item that is not a sub-item. */
export const OrgdeskFromTemplate = observer(function OrgdeskFromTemplate(props: {
  work: TNewWork;
  projectId: string | null;
}) {
  const { work, projectId } = props;
  return (
    <TemplateChip
      kind="work_item"
      projectId={projectId}
      template={work.template}
      onChoose={work.chooseTemplate}
      disabled={!!work.busy}
    />
  );
});

/** The window's body with a template chosen: what it asks for, what it would make, and the buttons. */
export const OrgdeskTemplateBody = observer(function OrgdeskTemplateBody({ work }: { work: TNewWork }) {
  const { watch } = useFormContext<TIssue>();
  const projectId = watch("project_id");
  const { template, close, setBusy } = work;
  const { data, error, mutate } = useSWR(template ? ["od-template", template.id] : null, () =>
    templateService.read(template!.id)
  );
  const onBusy = useCallback((busy: boolean) => setBusy(busy ? "add" : null), [setBusy]);
  const afterRun = useAfterRun();
  if (!template) return null;

  if (data?.payload)
    return (
      <UseTemplatePanel
        template={template}
        payload={data.payload}
        projectId={projectId || null}
        submitRef={work.submit}
        discard={(isChanged) => <LeaveButton isChanged={isChanged} />}
        onBusy={onBusy}
        onClose={close}
        onUsed={afterRun}
      />
    );
  return (
    <>
      <DialogMain>
        <DialogBody>
          <ReadNotice isRead={!!data} error={error as TOdError | undefined} onRetry={() => void mutate()} />
        </DialogBody>
      </DialogMain>
      <DialogActions>
        <LeaveButton isChanged={false} />
      </DialogActions>
    </>
  );
});
