// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { useParams } from "next/navigation";
import {
  CalendarOutline,
  CyclesOutline,
  DueDateOutline,
  LabelsOutline,
  MembersOutline,
  ModuleOutline,
  PriorityOutline,
  StartDateOutline,
  StateOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { ISSUE_PRIORITIES, STATE_GROUPS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useModule } from "@/hooks/store/use-module";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { fieldKeyOf } from "@/orgdesk/components/field-columns/keys";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TFieldType } from "@/orgdesk/fields/types";
import { useFields } from "@/orgdesk/fields/use-fields";
import { label as inLanguage } from "@/orgdesk/i18n/label";
import type { TConditionKind, TConditionOption, TConditionProperty } from "./types";

const FIELD_KIND: Record<TFieldType, TConditionKind> = {
  dropdown: "option",
  labels: "options",
  person: "person",
  number: "number",
  money: "money",
  rating: "number",
  progress: "number",
  text: "text",
  link: "text",
  long_text: "long_text",
  date: "date",
  datetime: "datetime",
  checkbox: "checkbox",
  relation: "item",
  file: "file",
};

/**
 * Filterable work-item properties for a project (or the organization-wide set when `project` is omitted):
 * Plane's built-in properties with options from Plane's stores, followed by the custom fields the caller can see.
 */
export function useItemProperties({ project }: { project?: string } = {}): TConditionProperty[] {
  const { workspaceSlug: rawSlug } = useParams();
  const workspaceSlug = rawSlug ? rawSlug.toString() : "";
  const { t, currentLocale } = useTranslation();

  const { getProjectById } = useProject();
  const { getProjectStateIds, getStateById } = useProjectState();
  const { getProjectLabelIds, getWorkspaceLabelIds, getLabelById } = useLabel();
  const { getProjectCycleIds, getCycleById } = useCycle();
  const { getProjectModuleIds, getModuleById } = useModule();
  const {
    project: { getProjectMemberIds },
    workspace: { getWorkspaceMemberIds },
    getUserDetails,
  } = useMember();

  const fieldPlace = useMemo(() => (project ? { project } : { organization: true as const }), [project]);
  const { fields } = useFields(fieldPlace);

  const projectDetails = project ? getProjectById(project) : undefined;
  const stateIds = project ? getProjectStateIds(project) : undefined;
  const labelIds = project
    ? getProjectLabelIds(project)
    : workspaceSlug
      ? getWorkspaceLabelIds(workspaceSlug)
      : undefined;
  const cycleIds = project && projectDetails?.cycle_view ? getProjectCycleIds(project) : undefined;
  const moduleIds = project && projectDetails?.module_view ? getProjectModuleIds(project) : undefined;
  const memberIds = project
    ? getProjectMemberIds(project, false)
    : workspaceSlug
      ? getWorkspaceMemberIds(workspaceSlug)
      : undefined;

  return useMemo(() => {
    const memberOptions: TConditionOption[] = (memberIds ?? [])
      .map((id) => getUserDetails(id))
      .filter((member): member is NonNullable<typeof member> => Boolean(member))
      .map((member) => ({
        id: member.id,
        label: member.display_name || member.email || member.id,
      }));

    const stateGroupOptions: TConditionOption[] = Object.values(STATE_GROUPS).map((group) => ({
      id: group.key,
      label: t(`od-filters:state_group.${group.key}`),
      color: group.color,
    }));

    const priorityOptions: TConditionOption[] = ISSUE_PRIORITIES.map((priority) => ({
      id: priority.key,
      label: t(`od-filters:priority.${priority.key}`),
    }));

    const labelOptions: TConditionOption[] = (labelIds ?? [])
      .map((id) => getLabelById(id))
      .filter((item): item is NonNullable<typeof item> => Boolean(item))
      .map((item) => ({ id: item.id, label: item.name, color: item.color }));

    const props: TConditionProperty[] = [];

    if (project) {
      const stateOptions: TConditionOption[] = (stateIds ?? [])
        .map((id) => getStateById(id))
        .filter((item): item is NonNullable<typeof item> => Boolean(item))
        .map((item) => ({ id: item.id, label: item.name, color: item.color }));
      props.push({
        key: "state_id",
        label: t("common.state"),
        icon: StateOutline,
        kind: "option",
        options: stateOptions,
      });
    }

    props.push(
      {
        key: "state_group",
        label: t("common.state_group"),
        icon: StateOutline,
        kind: "option",
        options: stateGroupOptions,
      },
      {
        key: "priority",
        label: t("common.priority"),
        icon: PriorityOutline,
        kind: "option",
        options: priorityOptions,
      },
      {
        key: "assignee_id",
        label: t("common.assignees"),
        icon: MembersOutline,
        kind: "person",
        options: memberOptions,
      },
      {
        key: "created_by_id",
        label: t("common.created_by"),
        icon: UserOutline,
        kind: "person",
        options: memberOptions,
      },
      {
        key: "subscriber_id",
        label: t("rich_filters.properties.subscriber"),
        icon: MembersOutline,
        kind: "person",
        options: memberOptions,
      },
      {
        key: "label_id",
        label: t("common.label"),
        icon: LabelsOutline,
        kind: "options",
        options: labelOptions,
      }
    );

    if (project && projectDetails?.cycle_view) {
      const cycleOptions: TConditionOption[] = (cycleIds ?? [])
        .map((id) => getCycleById(id))
        .filter((item): item is NonNullable<typeof item> => Boolean(item))
        .map((item) => ({ id: item.id, label: item.name }));
      props.push({
        key: "cycle_id",
        label: t("common.cycle"),
        icon: CyclesOutline,
        kind: "option",
        options: cycleOptions,
      });
    }

    if (project && projectDetails?.module_view) {
      const moduleOptions: TConditionOption[] = (moduleIds ?? [])
        .map((id) => getModuleById(id))
        .filter((item): item is NonNullable<typeof item> => Boolean(item))
        .map((item) => ({ id: item.id, label: item.name }));
      props.push({
        key: "module_id",
        label: t("common.module"),
        icon: ModuleOutline,
        kind: "option",
        options: moduleOptions,
      });
    }

    props.push(
      {
        key: "start_date",
        label: t("start_date"),
        icon: StartDateOutline,
        kind: "date",
      },
      {
        key: "target_date",
        label: t("target_date"),
        icon: DueDateOutline,
        kind: "date",
      },
      {
        key: "created_at",
        label: t("common.created_at"),
        icon: CalendarOutline,
        kind: "datetime",
      },
      {
        key: "updated_at",
        label: t("common.updated_at"),
        icon: CalendarOutline,
        kind: "datetime",
      }
    );

    for (const field of fields) {
      if (field.hidden_at) continue;
      const kind = FIELD_KIND[field.type];
      const activeOptions =
        kind === "option" || kind === "options"
          ? field.options
              .filter((option) => !option.archived)
              .map((option) => ({
                id: option.id,
                label: inLanguage(option.label, currentLocale),
                color: option.color || undefined,
              }))
          : kind === "person"
            ? memberOptions
            : undefined;
      props.push({
        key: fieldKeyOf(field.id),
        label: inLanguage(field.name, currentLocale),
        icon: FIELD_ICONS[field.type],
        kind,
        options: activeOptions,
        currency: field.config?.currency,
      });
    }

    return props;
  }, [
    project,
    projectDetails?.cycle_view,
    projectDetails?.module_view,
    stateIds,
    labelIds,
    cycleIds,
    moduleIds,
    memberIds,
    fields,
    currentLocale,
    t,
    getUserDetails,
    getLabelById,
    getStateById,
    getCycleById,
    getModuleById,
  ]);
}
