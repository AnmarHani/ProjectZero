// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import {
  CalendarOutline,
  ClipboardOutline,
  CustomersOutline,
  DueDateOutline,
  FolderOutline,
  LabelsOutline,
  MembersOutline,
  PriorityOutline,
  RequestOutline,
  StartDateOutline,
  StateOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { ISSUE_PRIORITIES, STATE_GROUPS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { formService } from "@/projectzero/forms/form.service";
import { meetingsService } from "@/projectzero/services/meetings.service";
import { CycleService } from "@/services/cycle.service";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import type {
  TConditionKind,
  TConditionOption,
  TConditionProperty,
} from "@/projectzero/components/condition-builder/types";
import { REQUEST_STATUSES } from "@/projectzero/components/requests/types";
import { useReadableClients } from "@/projectzero/clients/use-clients";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import { label as inLanguage } from "@/projectzero/i18n/label";
import type { TPlace } from "@/projectzero/services/access.service";
import { fieldService } from "@/projectzero/services/field.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { portalService } from "@/projectzero/services/portal.service";
import { unitService } from "@/projectzero/services/unit.service";
import { useTree } from "@/projectzero/places/use-tree";
import { useAccess } from "@/projectzero/store/use-access";
import { storedType } from "./editor/source-keys";
import type { TDashboardField } from "./editor/source-keys";
import { supportsCustomKeys } from "./editor/spec";
import type { TSource } from "./editor/spec";
import { useKnownDepartments } from "@/projectzero/fields/use-known-departments";
import { programOptions } from "@/projectzero/people/service-accounts";
import { useServiceAccounts } from "@/projectzero/people/use-service-accounts";

const cycleService = new CycleService();
const WORKS_ON_REQUESTS = new Set(["dept.requests.read_all", "dept.requests.resolve"]);

const STORED_TO_CONDITION_KIND: Record<string, TConditionKind> = {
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

const EMPTY_FIELDS: TDashboardField[] = [];

async function fetchVisibleFields(places: TPlace[]): Promise<TDashboardField[]> {
  const answers = await Promise.all(
    places.map(async (place) => {
      try {
        const { results } = await fieldService.list(place);
        return results as TDashboardField[];
      } catch (error) {
        if ((error as TPzError).code === "not_found") return [];
        throw error;
      }
    })
  );
  const byId = new Map<string, TDashboardField>();
  for (const list of answers) {
    for (const field of list) {
      if (!field.hidden_at && !byId.has(field.id)) byId.set(field.id, field);
    }
  }
  return [...byId.values()];
}

/**
 * Custom fields visible to the signed-in person for one dashboard source:
 * for `work_items`, all projects they can read; for `requests`, departments whose requests they work on.
 */
export function useSourceFields(source: TSource, enabled = true) {
  const { data: user } = useUser();
  const { me, isLoading: isLoadingAccess } = useAccess();
  const { tree, error: treeError } = useTree();

  const places = useMemo<TPlace[]>(() => {
    if (!me || (!supportsCustomKeys(source) && source !== "time_entries")) return [];
    if (source !== "requests") {
      return Object.entries(me.permissions.projects)
        .filter(([, perms]) => perms.includes("project.read"))
        .map<TPlace>(([id]) => ({ project: id }));
    }
    // A resolver can work on a single request type without a department-wide role.
    const departments = new Set(
      Object.entries(me.permissions.departments)
        .filter(([, perms]) => perms.some((perm) => WORKS_ON_REQUESTS.has(perm)))
        .map(([id]) => id)
    );
    for (const department of tree?.departments ?? []) {
      if (department.requests) departments.add(department.id);
    }
    return [...departments].map<TPlace>((id) => ({ department: id }));
  }, [me, source, tree]);

  const placesKey = useMemo(() => JSON.stringify(places), [places]);

  const { data, isLoading, error } = useSWR<TDashboardField[], TPzError>(
    enabled && user && places.length > 0 ? ["pz-dashboard-source-fields", user.id, source, placesKey] : null,
    () => fetchVisibleFields(places),
    { revalidateOnFocus: false }
  );

  return {
    fields: data ?? EMPTY_FIELDS,
    isLoading: enabled && (isLoadingAccess || isLoading || (source === "requests" && !tree && !treeError)),
    error,
  };
}

function fieldToProperty(
  field: TDashboardField,
  locale: string,
  memberOptions: TConditionOption[],
  knownDepartments: TConditionOption[] | undefined
): TConditionProperty | null {
  if (field.hidden_at) return null;
  const stored = storedType(field);
  if (!stored) return null;
  const kind = STORED_TO_CONDITION_KIND[stored];
  if (!kind) return null;
  const options =
    stored === "department"
      ? knownDepartments
      : kind === "option" || kind === "options"
        ? field.options
            .filter((option) => !option.archived)
            .map((option) => ({
              id: option.id,
              label: inLanguage(option.label, locale),
              color: option.color || undefined,
            }))
        : kind === "person"
          ? memberOptions
          : undefined;
  return {
    key: field.key,
    label: inLanguage(field.name, locale),
    icon: FIELD_ICONS[field.type],
    kind,
    options,
    currency: field.config?.currency,
  };
}

/** Full filter property list for one dashboard card source. */
export function useSourceProperties(source: TSource, enabled = true, sharedEditor = false): TConditionProperty[] {
  const { workspaceSlug: rawSlug } = useParams();
  const workspaceSlug = rawSlug ? rawSlug.toString() : "";
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { joinedProjectIds, getProjectById } = useProject();
  const { can } = useAccess();
  const { getWorkspaceLabelIds, getLabelById } = useLabel();
  const {
    workspace: { getWorkspaceMemberIds },
    getUserDetails,
  } = useMember();

  const { fields } = useSourceFields(source, enabled);
  const { data: knownDepartments } = useKnownDepartments(enabled && fields.some(({ type }) => type === "department"));
  const { data: cycles } = useSWR(
    enabled && workspaceSlug && user && source === "cycle_history"
      ? ["pz-dashboard-cycles", user.id, workspaceSlug]
      : null,
    () => cycleService.getWorkspaceCycles(workspaceSlug)
  );
  const { data: calendars } = useSWR(
    enabled && user && (source === "meetings" || source === "availability")
      ? ["pz-dashboard-calendars", user.id]
      : null,
    meetingsService.calendars
  );
  const { data: forms } = useSWR(
    enabled && user && source === "form_answers" ? ["pz-dashboard-forms", user.id] : null,
    formService.list
  );
  const { data: departments } = useSWR(
    enabled &&
      user &&
      ["requests", "pending_approvals", "approval_steps", "service_targets", "request_ratings"].includes(source)
      ? ["pz-dashboard-departments", user.id]
      : null,
    () => unitService.list("departments"),
    { revalidateOnFocus: false }
  );
  const { data: portalGroups } = useSWR(
    enabled && user && source === "requests" ? ["pz-dashboard-request-types", user.id] : null,
    () => portalService.types(),
    { revalidateOnFocus: false }
  );

  const clients = useReadableClients(enabled && source !== "requests");

  const labelIds = workspaceSlug ? getWorkspaceLabelIds(workspaceSlug) : undefined;
  const memberIds = workspaceSlug ? getWorkspaceMemberIds(workspaceSlug) : undefined;
  const accounts = useServiceAccounts();

  return useMemo(() => {
    if (!enabled) return [];

    if (source === "meetings" || source === "availability") {
      const properties = [
        {
          key: "calendar_id",
          label: t("pz-dashboards:editor.locations.meetings"),
          icon: UserOutline,
          kind: "option",
          options: (calendars?.results ?? []).map((person) => ({ id: person.id, label: person.name })),
        },
        { key: "starts_at", label: t("pz-dashboards:editor.keys.starts_at"), icon: CalendarOutline, kind: "datetime" },
      ] satisfies TConditionProperty[];
      return source === "availability" ? properties.slice(0, 1) : properties;
    }
    if (source === "form_answers")
      return [
        {
          key: "form",
          label: t("pz-dashboards:editor.keys.form"),
          icon: ClipboardOutline,
          kind: "option",
          options: (forms?.results ?? []).map(({ id, name }) => ({ id, label: name })),
        },
        {
          key: "answered_on",
          label: t("pz-dashboards:editor.keys.answered_on"),
          icon: CalendarOutline,
          kind: "date",
        },
      ];
    const department: TConditionProperty = {
      key: "department",
      label: t("pz-dashboards:editor.keys.department"),
      icon: FolderOutline,
      kind: "option",
      options: (departments ?? []).map((dept) => ({
        id: dept.id,
        label: inLanguage(dept.name, currentLocale),
      })),
    };
    if (source === "service_targets" || source === "request_ratings") {
      const properties: TConditionProperty[] = [department];
      const dates = source === "request_ratings" ? ["resolved_at"] : ["target_start", "target_due", "target_completed"];
      for (const key of dates)
        properties.push({ key, label: t(`pz-dashboards:editor.keys.${key}`), icon: CalendarOutline, kind: "datetime" });
      if (source === "service_targets") {
        for (const [key, options] of [
          ["target_kind", ["response", "resolution"]],
          ["target_state", ["scheduled", "at_risk", "late", "paused", "met", "missed"]],
        ] as const)
          properties.push({
            key,
            label: t(`pz-dashboards:editor.keys.${key}`),
            icon: StateOutline,
            kind: "option",
            options: options.map((id) => ({ id, label: t(`pz-dashboards:editor.${key}.${id}`) })),
          });
      }
      return properties;
    }
    if (source === "pending_approvals" || source === "approval_steps") {
      const data: TConditionProperty[] = [
        department,
        {
          key: "waiting_since",
          label: t("pz-dashboards:editor.keys.waiting_since"),
          icon: CalendarOutline,
          kind: "datetime",
        },
      ];
      if (source === "approval_steps") {
        for (const [key, choices] of [
          ["approval_state", ["active", "complete", "sent_back", "rejected", "cancelled"]],
          ["approval_target_state", ["scheduled", "at_risk", "late", "met", "missed", "unavailable"]],
        ] as const) {
          data.push({
            key,
            label: t(`pz-dashboards:editor.keys.${key}`),
            icon: StateOutline,
            kind: "option",
            options: choices.map((id) => ({ id, label: t(`pz-dashboards:editor.${key}.${id}`) })),
          });
        }
        for (const key of ["approval_decided_at", "approval_due_at"]) {
          data.push({ key, label: t(`pz-dashboards:editor.keys.${key}`), icon: CalendarOutline, kind: "datetime" });
        }
      }
      return data;
    }

    const memberOptions: TConditionOption[] = (memberIds ?? [])
      .map((id) => getUserDetails(id))
      .filter((member): member is NonNullable<typeof member> => Boolean(member))
      .map((member) => ({ id: member.id, label: member.display_name || member.email || member.id }));

    const priorityOptions: TConditionOption[] = ISSUE_PRIORITIES.map((priority) => ({
      id: priority.key,
      label: t(`pz-filters:priority.${priority.key}`),
    }));

    const labelOptions: TConditionOption[] = (labelIds ?? [])
      .map((id) => getLabelById(id))
      .filter((item): item is NonNullable<typeof item> => Boolean(item))
      .map((item) => ({ id: item.id, label: item.name, color: item.color }));

    const props: TConditionProperty[] =
      source !== "requests"
        ? [
            {
              key: "project_id",
              label: t("pz-dashboards:editor.keys.project_id"),
              icon: FolderOutline,
              kind: "option",
              options: (joinedProjectIds ?? [])
                .filter((id) => source !== "project_budgets" || can("project.money.read", { project: id }))
                .filter((id) => !sharedEditor || can("project.reports.create", { project: id }))
                .map((id) => getProjectById(id))
                .filter((project): project is NonNullable<typeof project> => Boolean(project))
                .map((project) => ({ id: project.id, label: project.name })),
            },
            {
              key: "client",
              allowEmpty: true,
              label: t("pz-dashboards:editor.keys.client"),
              icon: CustomersOutline,
              kind: "option",
              options: (clients ?? []).map(({ id, name }) => ({ id, label: name })),
            },
            {
              key: "state_group",
              label: t("common.state_group"),
              icon: StateOutline,
              kind: "option",
              options: Object.values(STATE_GROUPS).map((group) => ({
                id: group.key,
                label: t(`pz-filters:state_group.${group.key}`),
                color: group.color,
              })),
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
              allowEmpty: true,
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
              options: [...memberOptions, ...programOptions(accounts)],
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
            },
            { key: "start_date", label: t("start_date"), icon: StartDateOutline, kind: "date" },
            { key: "target_date", label: t("target_date"), icon: DueDateOutline, kind: "date" },
            { key: "created_at", label: t("common.created_at"), icon: CalendarOutline, kind: "datetime" },
            { key: "updated_at", label: t("common.updated_at"), icon: CalendarOutline, kind: "datetime" },
          ]
        : [
            department,
            {
              key: "type",
              label: t("pz-dashboards:editor.keys.type"),
              icon: RequestOutline,
              kind: "option",
              options: (portalGroups ?? []).flatMap((group) =>
                group.types.map((item) => ({
                  id: item.id,
                  label: inLanguage(item.name, currentLocale),
                }))
              ),
            },
            {
              key: "status",
              label: t("pz-dashboards:editor.keys.status"),
              icon: StateOutline,
              kind: "option",
              options: REQUEST_STATUSES.map((status) => ({
                id: status,
                label: t(`pz-dashboards:filters.status.${status}`),
              })),
            },
            {
              key: "requester",
              label: t("pz-dashboards:editor.keys.requester"),
              icon: UserOutline,
              kind: "person",
              options: [...memberOptions, ...programOptions(accounts)],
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
              allowEmpty: true,
              label: t("common.assignees"),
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
            },
            {
              key: "submitted_at",
              label: t("pz-dashboards:editor.keys.submitted_at"),
              icon: CalendarOutline,
              kind: "datetime",
            },
            {
              key: "opened_at",
              label: t("pz-dashboards:editor.keys.opened_at"),
              icon: CalendarOutline,
              kind: "datetime",
            },
            {
              key: "resolved_at",
              label: t("pz-dashboards:editor.keys.resolved_at"),
              icon: CalendarOutline,
              kind: "datetime",
            },
            {
              key: "closed_at",
              label: t("pz-dashboards:editor.keys.closed_at"),
              icon: CalendarOutline,
              kind: "datetime",
            },
            { key: "created_at", label: t("common.created_at"), icon: CalendarOutline, kind: "datetime" },
            { key: "updated_at", label: t("common.updated_at"), icon: CalendarOutline, kind: "datetime" },
          ];

    if (source === "project_budgets")
      return [
        ...props.filter((prop) => ["project_id", "client"].includes(prop.key)),
        {
          key: "budget_updated_at",
          label: t("pz-dashboards:editor.keys.budget_updated_at"),
          icon: CalendarOutline,
          kind: "datetime",
        },
      ];
    if (source === "status_history")
      props.unshift({
        key: "entered_at",
        label: t("pz-dashboards:editor.keys.entered_at"),
        icon: CalendarOutline,
        kind: "datetime",
      });
    if (source === "cycle_history") {
      props.unshift(
        {
          key: "snapshot_day",
          label: t("pz-dashboards:editor.keys.snapshot_day"),
          icon: CalendarOutline,
          kind: "date",
        },
        {
          key: "cycle_id",
          label: t("pz-dashboards:editor.keys.cycle_id"),
          icon: CalendarOutline,
          kind: "option",
          options: (cycles ?? [])
            .filter((cycle) => can("project.read", { project: cycle.project_id }))
            .map((cycle) => ({
              id: cycle.id,
              label: [getProjectById(cycle.project_id)?.identifier, cycle.name].filter(Boolean).join(" · "),
            })),
        }
      );
    }
    if (source === "time_entries") {
      props.unshift(
        { key: "entry_date", label: t("pz-dashboards:editor.keys.entry_date"), icon: CalendarOutline, kind: "date" },
        {
          key: "user_id",
          label: t("pz-dashboards:editor.keys.user_id"),
          icon: UserOutline,
          kind: "person",
          options: memberOptions,
        }
      );
    }
    for (const field of fields) {
      const prop = fieldToProperty(field, currentLocale, memberOptions, knownDepartments);
      if (prop) props.push(prop);
    }

    return props;
  }, [
    enabled,
    source,
    fields,
    departments,
    knownDepartments,
    portalGroups,
    calendars,
    forms,
    clients,
    cycles,
    joinedProjectIds,
    sharedEditor,
    can,
    labelIds,
    memberIds,
    accounts,
    currentLocale,
    t,
    getProjectById,
    getLabelById,
    getUserDetails,
  ]);
}

/**
 * Time entries support all parent work-item filters, plus the person and day on a time-only dashboard.
 * For a mix of sources, only offer properties supported by all of them.
 */
export function useDashboardProperties(sources: readonly TSource[]): TConditionProperty[] {
  const unique = new Set(sources);
  const itemSources = ["work_items", "time_entries", "cycle_history", "status_history", "project_budgets"] as const;
  const onlyItems = unique.size === 1 && itemSources.find((name) => unique.has(name));
  const needsWorkItems = unique.size === 0 || itemSources.some((name) => unique.has(name));
  const needsRequests = unique.has("requests");
  const hasTargets = unique.has("service_targets");
  const hasRatings = unique.has("request_ratings");
  const hasApprovals = unique.has("pending_approvals");
  const hasApprovalSteps = unique.has("approval_steps");
  const hasAvailability = unique.has("availability");
  const hasForms = unique.has("form_answers");
  const hasMeetings = unique.has("meetings") || hasAvailability;
  const mixedBudgets = unique.has("project_budgets") && unique.size > 1;
  const onlyCalendars = hasMeetings && !needsRequests && !needsWorkItems && !hasApprovals && !hasApprovalSteps;
  const service = useSourceProperties(hasTargets ? "service_targets" : "request_ratings", hasTargets || hasRatings);
  const meetings = useSourceProperties(hasAvailability ? "availability" : "meetings", onlyCalendars);

  const workItems = useSourceProperties(onlyItems || "work_items", needsWorkItems);
  const requests = useSourceProperties("requests", needsRequests && !hasApprovals && !hasApprovalSteps);
  const approvals = useSourceProperties("pending_approvals", hasApprovals && !needsWorkItems && !hasMeetings);

  const approvalSteps = useSourceProperties("approval_steps", hasApprovalSteps && !needsWorkItems && !hasMeetings);

  const forms = useSourceProperties("form_answers", hasForms && unique.size === 1);

  return useMemo(() => {
    // Nothing else has forms, so a dashboard with more than them has no condition for all of it.
    if (hasForms) return forms;
    if (hasTargets || hasRatings) {
      if (needsWorkItems || hasMeetings) return [];
      if (unique.size === 1) return service;
      return service.filter(
        (prop) =>
          prop.key === "department" || (unique.size === 2 && hasRatings && needsRequests && prop.key === "resolved_at")
      );
    }
    if (mixedBudgets)
      return needsRequests || hasApprovals || hasApprovalSteps || hasMeetings
        ? []
        : workItems.filter((prop) => ["project_id", "client"].includes(prop.key));
    if (hasMeetings) return meetings;
    if (hasApprovalSteps) {
      if (needsWorkItems) return [];
      if (needsRequests) return approvalSteps.filter((prop) => prop.key === "department");
      if (hasApprovals) return approvalSteps.filter((prop) => ["department", "waiting_since"].includes(prop.key));
      return approvalSteps;
    }
    if (hasApprovals) return needsRequests ? approvals.filter((prop) => prop.key === "department") : approvals;
    if (needsWorkItems && needsRequests) {
      const sharedKeys = new Set(requests.map((prop) => prop.key));
      return workItems.filter((prop) => sharedKeys.has(prop.key));
    }
    return needsRequests ? requests : workItems;
  }, [
    hasForms,
    forms,
    service,
    hasTargets,
    hasRatings,
    unique.size,
    mixedBudgets,
    needsWorkItems,
    needsRequests,
    workItems,
    requests,
    hasMeetings,
    meetings,
    hasApprovals,
    approvals,
    hasApprovalSteps,
    approvalSteps,
  ]);
}
