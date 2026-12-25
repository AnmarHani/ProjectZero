/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useLayoutEffect, useMemo } from "react";
import {
  AtOutline,
  CalendarOutline,
  CyclesOutline,
  DueDateOutline,
  LabelsOutline,
  MembersOutline,
  ModuleOutline,
  PriorityOutline,
  ProjectsOutline,
  StartDateOutline,
  StateOutline,
  UserOutline,
} from "@makeplane/propel/icons";
// plane imports
import { Avatar } from "@makeplane/propel/components/avatar";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { CycleGroupIcon, PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import type {
  ICycle,
  IState,
  IUserLite,
  TFilterConfig,
  IIssueLabel,
  IModule,
  IProject,
  TStateGroups, // PROJECTZERO-PATCH(WS1)
  TWorkItemFilterProperty,
} from "@plane/types";

import {
  getAssigneeFilterConfig,
  getCreatedAtFilterConfig,
  getCreatedByFilterConfig,
  getCycleFilterConfig,
  getFileURL,
  getLabelFilterConfig,
  getMentionFilterConfig,
  getModuleFilterConfig,
  getPriorityFilterConfig,
  getProjectFilterConfig,
  getStartDateFilterConfig,
  getStateFilterConfig,
  getStateGroupFilterConfig,
  getSubscriberFilterConfig,
  getTargetDateFilterConfig,
  getUpdatedAtFilterConfig,
  hasBlockedState, // PROJECTZERO-PATCH(WS1)
  isLoaderReady,
} from "@plane/utils";
// store hooks
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useModule } from "@/hooks/store/use-module";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
// plane web imports
import { useFiltersOperatorConfigs } from "@/hooks/rich-filters/use-filters-operator-configs";
// PROJECTZERO-PATCH(W12) begin
import { useUser } from "@/hooks/store/user";
import { useKnownDepartments } from "@/projectzero/fields/use-known-departments"; // PROJECTZERO-PATCH(W58)
import { useTeamFilter } from "@/projectzero/team-work/use-team-filter"; // PROJECTZERO-PATCH(WS3)
import { useClientFilter } from "@/projectzero/clients/use-client-filter"; // PROJECTZERO-PATCH(W86)
import { useFieldList } from "@/projectzero/fields/use-fields";
import { fieldFilterConfigs } from "@/projectzero/filters/field-configs";
import { withMeOption } from "@/projectzero/filters/me-option";
import { withPrograms } from "@/projectzero/people/service-accounts";
import { useServiceAccounts } from "@/projectzero/people/use-service-accounts";
import { hasVisibleFieldKeys, setVisibleFields } from "@/projectzero/filters/visible-fields";
// PROJECTZERO-PATCH(W12) end

export type TWorkItemFiltersEntityProps = {
  workspaceSlug: string;
  cycleIds?: string[];
  labelIds?: string[];
  memberIds?: string[];
  moduleIds?: string[];
  projectId?: string;
  projectIds?: string[];
  stateIds?: string[];
};

export type TUseWorkItemFiltersConfigProps = {
  allowedFilters: TWorkItemFilterProperty[];
} & TWorkItemFiltersEntityProps;

export type TWorkItemFiltersConfig = {
  areAllConfigsInitialized: boolean;
  areFieldsReady: boolean; // PROJECTZERO-PATCH(W12)
  configs: TFilterConfig<TWorkItemFilterProperty>[];
  configMap: {
    [key in TWorkItemFilterProperty]?: TFilterConfig<TWorkItemFilterProperty>;
  };
  isFilterEnabled: (key: TWorkItemFilterProperty) => boolean;
  members: IUserLite[];
};

export const useWorkItemFiltersConfig = (props: TUseWorkItemFiltersConfigProps): TWorkItemFiltersConfig => {
  const { allowedFilters, cycleIds, labelIds, memberIds, moduleIds, projectId, projectIds, stateIds, workspaceSlug } =
    props;
  // store hooks
  const { loader: projectLoader, getProjectById } = useProject();
  const { getCycleById } = useCycle();
  const { getLabelById } = useLabel();
  const { getModuleById } = useModule();
  const { getStateById, workspaceStates } = useProjectState(); // PROJECTZERO-PATCH(WS1)
  const { getUserDetails } = useMember();
  // PROJECTZERO-PATCH(W12) begin
  const { data: currentUser } = useUser();
  const fieldPlace = useMemo(() => (projectId ? { project: projectId } : { organization: true as const }), [projectId]);
  const { data: fieldList, isLoading: isFieldsLoading, error: fieldsError } = useFieldList(fieldPlace);
  // PROJECTZERO-PATCH(W12) end
  // plane hooks
  const { t, currentLocale } = useTranslation();
  // derived values
  const operatorConfigs = useFiltersOperatorConfigs({ workspaceSlug });
  const filtersToShow = useMemo(() => new Set(allowedFilters), [allowedFilters]);
  const project = useMemo(() => getProjectById(projectId), [projectId, getProjectById]);
  const members: IUserLite[] | undefined = useMemo(
    () =>
      memberIds
        ? (memberIds.map((memberId) => getUserDetails(memberId)).filter((member) => member) as IUserLite[])
        : undefined,
    [memberIds, getUserDetails]
  );
  const workItemStates: IState[] | undefined = useMemo(
    () =>
      stateIds ? (stateIds.map((stateId) => getStateById(stateId)).filter((state) => state) as IState[]) : undefined,
    [stateIds, getStateById]
  );
  const workItemLabels: IIssueLabel[] | undefined = useMemo(
    () =>
      labelIds
        ? (labelIds.map((labelId) => getLabelById(labelId)).filter((label) => label) as IIssueLabel[])
        : undefined,
    [labelIds, getLabelById]
  );
  const cycles = useMemo(
    () => (cycleIds ? (cycleIds.map((cycleId) => getCycleById(cycleId)).filter((cycle) => cycle) as ICycle[]) : []),
    [cycleIds, getCycleById]
  );
  const modules = useMemo(
    () =>
      moduleIds ? (moduleIds.map((moduleId) => getModuleById(moduleId)).filter((module) => module) as IModule[]) : [],
    [moduleIds, getModuleById]
  );
  const projects = useMemo(
    () =>
      projectIds ? (projectIds.map((id) => getProjectById(id)).filter((projectItem) => projectItem) as IProject[]) : [],
    [projectIds, getProjectById]
  );
  // PROJECTZERO-PATCH(W12) begin
  const fieldsPending = !currentUser || isFieldsLoading || (!fieldList && !fieldsError);
  const customFields = useMemo(() => (fieldsError ? [] : (fieldList?.results ?? [])), [fieldList, fieldsError]);
  useLayoutEffect(() => {
    if (currentUser && !fieldsPending) setVisibleFields(currentUser.id, projectId, customFields);
  }, [currentUser, fieldsPending, projectId, customFields]);
  const areFieldsReady = hasVisibleFieldKeys(currentUser?.id, projectId);
  const areAllConfigsInitialized = useMemo(
    () => isLoaderReady(projectLoader) && !fieldsPending,
    [projectLoader, fieldsPending]
  );
  const meLabel = t("pz-filters:me");
  const accounts = useServiceAccounts();
  const membersWithMe = useMemo(
    () => (members ? withMeOption(members, currentUser?.id, meLabel) : undefined),
    [members, currentUser?.id, meLabel]
  );
  const renderMemberIcon = useCallback(
    (memberDetails: IUserLite) => {
      const displayName = memberDetails.id === currentUser?.id ? currentUser.display_name : memberDetails.display_name;
      return (
        <Avatar
          alt={memberDetails.display_name}
          fallback={displayName?.[0]?.toUpperCase()}
          src={getFileURL(memberDetails.avatar_url)}
          size="2xs"
        />
      );
    },
    [currentUser?.id, currentUser?.display_name]
  );
  // PROJECTZERO-PATCH(W12) end

  // translated filter labels; plain strings, so the configs below only rebuild when the language changes
  const filterLabels = {
    state_group: t("common.state_group"),
    state_id: t("common.state"),
    label_id: t("common.label"),
    cycle_id: t("common.cycle"),
    module_id: t("common.module"),
    assignee_id: t("common.assignees"),
    mention_id: t("mentions"),
    created_by_id: t("common.created_by"),
    subscriber_id: t("rich_filters.properties.subscriber"),
    priority: t("common.priority"),
    start_date: t("start_date"),
    target_date: t("target_date"),
    created_at: t("common.created_at"),
    updated_at: t("common.updated_at"),
    project_id: t("common.projects"),
  };

  /**
   * Checks if a filter is enabled based on the filters to show.
   * @param key - The filter key.
   * @param level - The level of the filter.
   * @returns True if the filter is enabled, false otherwise.
   */
  const isFilterEnabled = useCallback((key: TWorkItemFilterProperty) => filtersToShow.has(key), [filtersToShow]);

  // PROJECTZERO-PATCH(WS1) begin
  const includeBlocked = hasBlockedState(workItemStates ?? (projectId ? undefined : workspaceStates));
  const stateGroupLabel = useCallback((group: TStateGroups) => t(`pz-filters:state_group.${group}`), [t]);
  // PROJECTZERO-PATCH(WS1) end
  // state group filter config
  const stateGroupFilterConfig = useMemo(
    () =>
      getStateGroupFilterConfig<TWorkItemFilterProperty>("state_group")({
        label: filterLabels.state_group,
        isEnabled: isFilterEnabled("state_group"),
        filterIcon: StateOutline,
        getOptionIcon: (stateGroupKey) => <StateGroupIcon stateGroup={stateGroupKey} />,
        includeBlocked, // PROJECTZERO-PATCH(WS1)
        getGroupLabel: stateGroupLabel, // PROJECTZERO-PATCH(WS1)
        ...operatorConfigs,
      }),
    [isFilterEnabled, operatorConfigs, filterLabels.state_group, includeBlocked, stateGroupLabel] // PROJECTZERO-PATCH(WS1)
  );

  // state filter config
  const stateFilterConfig = useMemo(
    () =>
      getStateFilterConfig<TWorkItemFilterProperty>("state_id")({
        label: filterLabels.state_id,
        isEnabled: isFilterEnabled("state_id") && workItemStates !== undefined,
        filterIcon: StateOutline,
        getOptionIcon: (state) => <StateGroupIcon stateGroup={state.group} color={state.color} />,
        states: workItemStates ?? [],
        ...operatorConfigs,
      }),
    [isFilterEnabled, workItemStates, operatorConfigs, filterLabels.state_id]
  );

  // label filter config
  const labelFilterConfig = useMemo(
    () =>
      getLabelFilterConfig<TWorkItemFilterProperty>("label_id")({
        label: filterLabels.label_id,
        isEnabled: isFilterEnabled("label_id") && workItemLabels !== undefined,
        filterIcon: LabelsOutline,
        labels: workItemLabels ?? [],
        getOptionIcon: (color) => (
          <span className="flex size-2.5 flex-shrink-0 rounded-full" style={{ backgroundColor: color }} />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, workItemLabels, operatorConfigs, filterLabels.label_id]
  );

  // cycle filter config
  const cycleFilterConfig = useMemo(
    () =>
      getCycleFilterConfig<TWorkItemFilterProperty>("cycle_id")({
        label: filterLabels.cycle_id,
        isEnabled: isFilterEnabled("cycle_id") && project?.cycle_view === true && cycles !== undefined,
        filterIcon: CyclesOutline,
        getOptionIcon: (cycleGroup) => <CycleGroupIcon cycleGroup={cycleGroup} className="h-3.5 w-3.5 flex-shrink-0" />,
        cycles: cycles ?? [],
        ...operatorConfigs,
      }),
    [isFilterEnabled, project?.cycle_view, cycles, operatorConfigs, filterLabels.cycle_id]
  );

  // module filter config
  const moduleFilterConfig = useMemo(
    () =>
      getModuleFilterConfig<TWorkItemFilterProperty>("module_id")({
        label: filterLabels.module_id,
        isEnabled: isFilterEnabled("module_id") && project?.module_view === true && modules !== undefined,
        filterIcon: ModuleOutline,
        getOptionIcon: () => <ModuleOutline className="h-3 w-3 flex-shrink-0" />,
        modules: modules ?? [],
        ...operatorConfigs,
      }),
    [isFilterEnabled, project?.module_view, modules, operatorConfigs, filterLabels.module_id]
  );

  // assignee filter config
  const assigneeFilterConfig = useMemo(
    () =>
      getAssigneeFilterConfig<TWorkItemFilterProperty>("assignee_id")({
        label: filterLabels.assignee_id,
        isEnabled: isFilterEnabled("assignee_id") && membersWithMe !== undefined, // PROJECTZERO-PATCH(W12)
        filterIcon: MembersOutline,
        members: membersWithMe ?? [], // PROJECTZERO-PATCH(W12)
        getOptionIcon: renderMemberIcon, // PROJECTZERO-PATCH(W12)
        ...operatorConfigs,
      }),
    [isFilterEnabled, membersWithMe, renderMemberIcon, operatorConfigs, filterLabels.assignee_id] // PROJECTZERO-PATCH(W12)
  );

  // mention filter config
  const mentionFilterConfig = useMemo(
    () =>
      getMentionFilterConfig<TWorkItemFilterProperty>("mention_id")({
        label: filterLabels.mention_id,
        isEnabled: isFilterEnabled("mention_id") && members !== undefined,
        filterIcon: AtOutline,
        members: members ?? [],
        getOptionIcon: (memberDetails) => (
          <Avatar
            alt={memberDetails.display_name}
            fallback={memberDetails.display_name?.[0]?.toUpperCase()}
            src={getFileURL(memberDetails.avatar_url)}
            size="2xs"
          />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, members, operatorConfigs, filterLabels.mention_id]
  );

  // created by filter config
  const createdByFilterConfig = useMemo(
    () =>
      getCreatedByFilterConfig<TWorkItemFilterProperty>("created_by_id")({
        label: filterLabels.created_by_id,
        isEnabled: isFilterEnabled("created_by_id") && membersWithMe !== undefined, // PROJECTZERO-PATCH(W12)
        filterIcon: UserOutline,
        members: withPrograms(membersWithMe ?? [], accounts), // PROJECTZERO-PATCH(W12)
        getOptionIcon: renderMemberIcon, // PROJECTZERO-PATCH(W12)
        ...operatorConfigs,
      }),
    [isFilterEnabled, membersWithMe, accounts, renderMemberIcon, operatorConfigs, filterLabels.created_by_id] // PROJECTZERO-PATCH(W12)
  );

  // subscriber filter config
  const subscriberFilterConfig = useMemo(
    () =>
      getSubscriberFilterConfig<TWorkItemFilterProperty>("subscriber_id")({
        label: filterLabels.subscriber_id,
        isEnabled: isFilterEnabled("subscriber_id") && membersWithMe !== undefined, // PROJECTZERO-PATCH(W12)
        filterIcon: MembersOutline,
        members: membersWithMe ?? [], // PROJECTZERO-PATCH(W12)
        getOptionIcon: renderMemberIcon, // PROJECTZERO-PATCH(W12)
        ...operatorConfigs,
      }),
    [isFilterEnabled, membersWithMe, renderMemberIcon, operatorConfigs, filterLabels.subscriber_id] // PROJECTZERO-PATCH(W12)
  );

  // priority filter config
  const priorityFilterConfig = useMemo(
    () =>
      getPriorityFilterConfig<TWorkItemFilterProperty>("priority")({
        label: filterLabels.priority,
        isEnabled: isFilterEnabled("priority"),
        filterIcon: PriorityOutline,
        getOptionIcon: (priority) => <PriorityIcon priority={priority} />,
        ...operatorConfigs,
      }),
    [isFilterEnabled, operatorConfigs, filterLabels.priority]
  );

  // start date filter config
  const startDateFilterConfig = useMemo(
    () =>
      getStartDateFilterConfig<TWorkItemFilterProperty>("start_date")({
        label: filterLabels.start_date,
        isEnabled: true,
        filterIcon: StartDateOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs, filterLabels.start_date]
  );

  // target date filter config
  const targetDateFilterConfig = useMemo(
    () =>
      getTargetDateFilterConfig<TWorkItemFilterProperty>("target_date")({
        label: filterLabels.target_date,
        isEnabled: true,
        filterIcon: DueDateOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs, filterLabels.target_date]
  );

  // created at filter config
  const createdAtFilterConfig = useMemo(
    () =>
      getCreatedAtFilterConfig<TWorkItemFilterProperty>("created_at")({
        label: filterLabels.created_at,
        isEnabled: true,
        filterIcon: CalendarOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs, filterLabels.created_at]
  );

  // updated at filter config
  const updatedAtFilterConfig = useMemo(
    () =>
      getUpdatedAtFilterConfig<TWorkItemFilterProperty>("updated_at")({
        label: filterLabels.updated_at,
        isEnabled: true,
        filterIcon: CalendarOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs, filterLabels.updated_at]
  );

  // project filter config
  const projectFilterConfig = useMemo(
    () =>
      getProjectFilterConfig<TWorkItemFilterProperty>("project_id")({
        label: filterLabels.project_id,
        isEnabled: isFilterEnabled("project_id") && projects !== undefined,
        filterIcon: ProjectsOutline,
        projects: projects,
        getOptionIcon: (projectItem) => <Logo logo={projectItem.logo_props} size={12} />,
        ...operatorConfigs,
      }),
    [isFilterEnabled, projects, operatorConfigs, filterLabels.project_id]
  );

  // PROJECTZERO-PATCH(W12) begin
  const teamConfig = useTeamFilter(projectId, operatorConfigs.allowedOperators); // PROJECTZERO-PATCH(WS3)
  const clientConfig = useClientFilter(!projectId, operatorConfigs.allowedOperators); // PROJECTZERO-PATCH(W86)
  const { data: departments } = useKnownDepartments(customFields.some(({ type }) => type === "department")); // PROJECTZERO-PATCH(W58)
  const customFieldConfigs = useMemo(
    () =>
      fieldsError
        ? []
        : fieldFilterConfigs(fieldList?.results ?? [], membersWithMe ?? [], currentLocale, {
            allowedOperators: operatorConfigs.allowedOperators,
            getMemberIcon: renderMemberIcon,
            departments, // PROJECTZERO-PATCH(W58)
          }),
    [
      fieldsError,
      fieldList,
      membersWithMe,
      currentLocale,
      operatorConfigs.allowedOperators,
      renderMemberIcon,
      departments, // PROJECTZERO-PATCH(W58)
    ]
  );

  const configMap: TWorkItemFiltersConfig["configMap"] = {
    project_id: projectFilterConfig,
    state_group: stateGroupFilterConfig,
    state_id: stateFilterConfig,
    label_id: labelFilterConfig,
    cycle_id: cycleFilterConfig,
    module_id: moduleFilterConfig,
    assignee_id: assigneeFilterConfig,
    mention_id: mentionFilterConfig,
    created_by_id: createdByFilterConfig,
    subscriber_id: subscriberFilterConfig,
    priority: priorityFilterConfig,
    start_date: startDateFilterConfig,
    target_date: targetDateFilterConfig,
    created_at: createdAtFilterConfig,
    updated_at: updatedAtFilterConfig,
  };
  configMap[teamConfig.id] = teamConfig; // PROJECTZERO-PATCH(WS3)
  configMap[clientConfig.id] = clientConfig; // PROJECTZERO-PATCH(W86)
  for (const config of customFieldConfigs) configMap[config.id] = config;
  // PROJECTZERO-PATCH(W12) end

  return {
    areAllConfigsInitialized,
    areFieldsReady, // PROJECTZERO-PATCH(W12)
    configs: [
      stateFilterConfig,
      stateGroupFilterConfig,
      assigneeFilterConfig,
      priorityFilterConfig,
      projectFilterConfig,
      mentionFilterConfig,
      labelFilterConfig,
      cycleFilterConfig,
      moduleFilterConfig,
      startDateFilterConfig,
      targetDateFilterConfig,
      createdAtFilterConfig,
      updatedAtFilterConfig,
      createdByFilterConfig,
      subscriberFilterConfig,
      teamConfig, // PROJECTZERO-PATCH(WS3)
      clientConfig, // PROJECTZERO-PATCH(W86)
      ...customFieldConfigs, // PROJECTZERO-PATCH(W12)
    ],
    configMap, // PROJECTZERO-PATCH(W12)
    isFilterEnabled,
    members: members ?? [],
  };
};
