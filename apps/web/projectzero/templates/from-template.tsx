// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useContext, useState } from "react";
import { useFormContext } from "react-hook-form";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronDownOutline, CloseOutline, TemplatesOutline } from "@makeplane/propel/icons";
import {
  Combobox,
  ComboboxCollection,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxGroup,
  ComboboxGroupLabel,
  ComboboxItem,
  ComboboxList,
  ComboboxSearch,
  ComboboxTrigger,
} from "@makeplane/propel/components/combobox";
import useDebounce from "@/hooks/use-debounce";
import { useUser } from "@/hooks/store/user";
import { PublishedOutline } from "./library-details";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { LeaveButton } from "@/projectzero/components/requests/new-request/leave";
import type { TNewWork } from "@/projectzero/components/requests/new-request/use-new-work";
import { useTree } from "@/projectzero/places/use-tree";
import { templateService } from "@/projectzero/services/template.service";
import type { TTemplate, TTemplateKind } from "@/projectzero/services/template.service";
import { GROUPS, groupOf, placeAt, placeOf } from "./groups";
import type { TGroup } from "./groups";
import { ProjectZeroUseTemplate } from "./use/use-template";
import { TemplateUsed } from "./use-dialog";
import { useAfterRun } from "./use-after-run";

type ChipProps = {
  kind: TTemplateKind;
  /** The project it is used in, which also puts first the templates shared with it. */
  projectId: string | null;
  /** Where a new project will be, for a Project template. */
  where?: { department?: string | null; folder?: string | null };
  template?: TTemplate | null;
  onChoose: (template: TTemplate | null) => void;
  disabled?: boolean;
};

/**
 * "From template" in one of Plane's New windows: the templates of its kind that one may use, grouped by where they are
 * shared. Without any, there is no chip. With one chosen, it names the template and can be removed.
 */
export const TemplateChip = observer(function TemplateChip(props: ChipProps) {
  const { kind, projectId, where, template, onChoose, disabled = false } = props;
  const { t, currentLocale } = useTranslation();
  const { data: me } = useUser();
  const [opened, setOpened] = useState(false);
  const [highlight, setHighlight] = useState<TTemplate | undefined>();
  const focused = useDebounce(opened ? highlight : undefined, 150);
  const { data: detail } = useSWR(
    opened && focused?.id && focused.id === highlight?.id
      ? ["pz-template-picker-outline", me?.id, currentLocale, focused.id, focused.version?.number]
      : null,
    () => templateService.read(focused!.id)
  );
  const { tree } = useTree();
  const forProject = kind === "project" ? null : projectId;
  const { data, error, mutate } = useSWR(
    kind === "project" || projectId ? ["pz-templates-for", me?.id, currentLocale, kind, forProject] : null,
    async () => {
      const results: TTemplate[] = [];
      let cursor: string | null = null;
      do {
        // Each page supplies the cursor for the next one.
        // oxlint-disable-next-line no-await-in-loop
        const page = await templateService.list({ kind, project: forProject, cursor });
        results.push(...page.results);
        cursor = page.next_cursor;
      } while (cursor);
      return results;
    }
  );
  const place = where ? placeAt(tree, where.department, where.folder) : placeOf(tree, projectId);

  const options = (data ?? []).filter((each) => each.kind === kind && each.can.use && each.version && !each.hidden);
  const sections = GROUPS.map((group) => ({
    group,
    items: options.filter((item) => groupOf(item, forProject, place) === group),
  })).filter((section) => section.items.length);
  if (!template && !error && !options.length) return null;

  const groupName = (group: TGroup) => {
    if (group === "department") return place.department?.label ?? place.folder?.label ?? "";
    if (group === "here" || group === "organization") return t(`pz-templates:from.${group}`);
    return t(`pz-templates:origin.${group}`);
  };
  const title = t("pz-templates:from.choose");
  const trigger = template ? t("pz-templates:from.chosen", { name: template.name.label }) : title;
  const search = t("pz-templates:search");
  return (
    <div className="flex min-w-0 items-center">
      <Combobox<TTemplate>
        items={sections}
        value={options.find((item) => item.id === template?.id) ?? null}
        autoHighlight
        disabled={disabled}
        isItemEqualToValue={(a, b) => a.id === b.id}
        itemToStringLabel={(item) => item.name.label}
        filter={(item, query) =>
          [item.name.label, item.description.label].some((text) =>
            text.toLowerCase().includes(query.trim().toLowerCase())
          )
        }
        onOpenChange={(open, { reason, event }) => {
          if (reason === "escape-key") event.stopImmediatePropagation();
          setOpened(open);
          if (!open) setHighlight(undefined);
        }}
        onItemHighlighted={setHighlight}
        onValueChange={(value, { reason }) => {
          if (value && reason !== "escape-key") onChoose(value);
        }}
      >
        <ComboboxTrigger
          aria-label={trigger}
          variant="pill"
          size="md"
          icon={<TemplatesOutline className="size-3.5" aria-hidden="true" />}
          trailing={<ChevronDownOutline className="size-2.5" aria-hidden="true" />}
        >
          <span className="max-w-56 truncate">{trigger}</span>
        </ComboboxTrigger>
        <ComboboxContent aria-label={title} search={<ComboboxSearch aria-label={search} placeholder={search} />}>
          <div className="grid max-h-[55dvh] w-[min(19rem,calc(100vw-3rem))] min-w-0 overflow-hidden md:w-[min(37rem,calc(100vw-4rem))] md:grid-cols-2">
            <div className="min-w-0 overflow-auto">
              {error && !data && (
                <div role="alert" className="flex items-center gap-2 p-2 text-body-xs-regular">
                  {t("pz-templates:could_not_load")}
                  <Button
                    variant="secondary"
                    size="xs"
                    stretch="auto"
                    label={t("common.retry")}
                    onClick={() => void mutate()}
                  />
                </div>
              )}
              <ComboboxEmpty>{t("pz-templates:none_found")}</ComboboxEmpty>
              <ComboboxList aria-label={title}>
                {({ group, items }: (typeof sections)[number]) => (
                  <ComboboxGroup key={group} items={items}>
                    <ComboboxGroupLabel>{groupName(group)}</ComboboxGroupLabel>
                    <ComboboxCollection>
                      {(item: TTemplate) => (
                        <ComboboxItem
                          key={item.id}
                          value={item}
                          label={item.name.label}
                          trailing={<span className="text-body-xs-regular text-tertiary">{item.counts.items}</span>}
                        />
                      )}
                    </ComboboxCollection>
                  </ComboboxGroup>
                )}
              </ComboboxList>
            </div>
            <aside className="hidden min-w-0 overflow-auto border-s border-subtle p-3 md:block">
              {detail?.payload && detail.id === highlight?.id && detail.can.use && (
                <PublishedOutline payload={detail.payload} />
              )}
            </aside>
          </div>
        </ComboboxContent>
      </Combobox>
      {template && !disabled && (
        <IconButton
          variant="ghost"
          size="xs"
          aria-label={t("pz-templates:from.remove", { name: template.name.label })}
          icon={<Icon icon={CloseOutline} />}
          onClick={() => onChoose(null)}
        />
      )}
    </div>
  );
});

export const TemplatePicker = TemplateChip;

/** The chip in Plane's New work item window, beside the project chip, for a new work item that is not a sub-item. */
export const ProjectZeroFromTemplate = observer(function ProjectZeroFromTemplate(props: {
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
export const ProjectZeroTemplateBody = observer(function ProjectZeroTemplateBody({ work }: { work: TNewWork }) {
  const { watch } = useFormContext<TIssue>();
  const projectId = watch("project_id");
  const { template, close, setBusy } = work;
  const onBusy = useCallback((busy: boolean) => setBusy(busy ? "add" : null), [setBusy]);
  const afterRun = useAfterRun();
  const afterUse = useContext(TemplateUsed);
  if (!template) return null;

  return (
    <ProjectZeroUseTemplate
      templateId={template.id}
      target={projectId ? { project: projectId } : null}
      submitRef={work.submit}
      discard={(isChanged) => <LeaveButton isChanged={isChanged} />}
      onBusy={onBusy}
      onClose={close}
      onDone={(run) => {
        afterRun(run);
        afterUse?.(run);
      }}
    />
  );
});
