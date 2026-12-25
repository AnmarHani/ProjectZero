// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { useParams } from "next/navigation";
import {
  CalendarOutline,
  CyclesOutline,
  DueDateOutline,
  HourglassOutline,
  LabelsOutline,
  MembersOutline,
  ModuleOutline,
  PriorityOutline,
  StartDateOutline,
  StateOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { ISSUE_PRIORITIES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { hasBlockedState, visibleStateGroups } from "@plane/utils";
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useModule } from "@/hooks/store/use-module";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { fieldKeyOf } from "@/projectzero/components/field-columns/keys";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import { storedType } from "@/projectzero/fields/types";
import type { TFieldType } from "@/projectzero/fields/types";
import { programOptions } from "@/projectzero/people/service-accounts";
import { useServiceAccounts } from "@/projectzero/people/use-service-accounts";
import { useFields } from "@/projectzero/fields/use-fields";
import { useKnownDepartments } from "@/projectzero/fields/use-known-departments";
import { label as inLanguage } from "@/projectzero/i18n/label";
import type { TConditionKind, TConditionOption, TConditionProperty } from "./types";

export const FIELD_KIND: Record<Exclude<TFieldType, "formula">, TConditionKind> = {
  dropdown: "option",
  labels: "options",
  person: "person",
  people: "person",
  department: "option",
  number: "number",
  money: "money",
  rating: "number",
  progress: "number",
  text: "text",
  link: "text",
  email: "text",
  phone: "text",
  long_text: "long_text",
  date: "date",
  datetime: "datetime",
  checkbox: "checkbox",
  relation: "item",
  file: "file",
  files: "file",
};

/**
 * Filterable work-item properties for a project (or the organization-wide set when `project` is omitted):
 * Plane's built-in properties with options from Plane's stores, followed by the custom fields the caller can see.
 */
export function useItemProperties({
  project,
  department,
  loadFields = true,
}: { project?: string; department?: string; loadFields?: boolean } = {}): TConditionProperty[] {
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

  const fieldPlace = useMemo(() => {
    if (!loadFields) return null;
    if (project) return { project };
    if (department) return { department };
    return { organization: true as const };
  }, [project, department, loadFields]);
  const { fields } = useFields(fieldPlace);
  const { data: departments } = useKnownDepartments(fields.some(({ type }) => type === "department"));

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
  const accounts = useServiceAccounts();

  return useMemo(() => {
    const memberOptions: TConditionOption[] = (memberIds ?? [])
      .map((id) => getUserDetails(id))
      .filter((member): member is NonNullable<typeof member> => Boolean(member))
      .map((member) => ({
        id: member.id,
        label: member.display_name || member.email || member.id,
      }));
    const creatorOptions = [...memberOptions, ...programOptions(accounts)];

    const states = (stateIds ?? [])
      .map((id) => getStateById(id))
      .filter((state): state is NonNullable<typeof state> => Boolean(state));
    const stateGroupOptions: TConditionOption[] = visibleStateGroups(!project || hasBlockedState(states)).map(
      (group) => ({
        id: group.key,
        label: t(`pz-filters:state_group.${group.key}`),
        color: group.color,
      })
    );

    const priorityOptions: TConditionOption[] = ISSUE_PRIORITIES.map((priority) => ({
      id: priority.key,
      label: t(`pz-filters:priority.${priority.key}`),
    }));

    const labelOptions: TConditionOption[] = (labelIds ?? [])
      .map((id) => getLabelById(id))
      .filter((item): item is NonNullable<typeof item> => Boolean(item))
      .map((item) => ({ id: item.id, label: item.name, color: item.color }));

    const props: TConditionProperty[] = [];

    if (project) {
      const stateOptions: TConditionOption[] = states.map((item) => ({
        id: item.id,
        label: item.name,
        color: item.color,
      }));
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
        options: creatorOptions,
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
      },
      {
        key: "effort",
        label: t("pz-effort:estimate_hours"),
        icon: HourglassOutline,
        kind: "number",
      }
    );

    for (const field of fields) {
      if (field.hidden_at) continue;
      const stored = storedType(field);
      if (!stored) continue;
      const kind = FIELD_KIND[stored];
      const activeOptions =
        stored === "department"
          ? departments
          : kind === "option" || kind === "options"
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
    accounts,
    fields,
    departments,
    currentLocale,
    t,
    getUserDetails,
    getLabelById,
    getStateById,
    getCycleById,
    getModuleById,
  ]);
}
