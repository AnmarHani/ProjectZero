// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect } from "react";
import { useParams } from "react-router";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { useFields } from "@/projectzero/fields/use-fields";
import { label } from "@/projectzero/i18n/label";
import type { TPayload } from "../../services/template.service";
import { usesStart } from "../variables";
import type { Column } from "./grid";
import { projectDetails } from "./grid";

/** Suggestions are limited to this destination. The server checks every pasted or typed name. */
export function useColumns(payload: TPayload, project: string | null) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const {
    getUserDetails,
    project: { getProjectMemberIds, fetchProjectMembers },
    workspace: { workspaceMemberIds, fetchWorkspaceMembers, isUserSuspended },
  } = useMember();
  const inProject = project ? getProjectMemberIds(project, false) : undefined;
  const isProject = payload.kind === "project";
  useEffect(() => {
    if (!workspaceSlug) return;
    if (isProject && !workspaceMemberIds) void fetchWorkspaceMembers(workspaceSlug).catch(() => undefined);
    else if (project && !inProject) void fetchProjectMembers(workspaceSlug, project).catch(() => undefined);
  }, [workspaceSlug, project, inProject, isProject, workspaceMemberIds, fetchWorkspaceMembers, fetchProjectMembers]);
  const roster = (isProject ? workspaceMemberIds : inProject) ?? [];
  const people = new Map<string, string>();
  for (const id of roster) {
    const display = getUserDetails(id)?.display_name;
    if (display && workspaceSlug && !isUserSuspended(id, workspaceSlug)) people.set(id, display);
  }
  const names = Array.from(people.values());
  const { byId, error } = useFields(
    project && payload.variables.some((v) => v.options_from && typeof v.options_from === "object") ? { project } : null
  );
  const columns: Column[] = [];
  if (isProject)
    columns.push(
      { key: "project.name", type: "text", label: t("pz-templates:many.project_name") },
      { key: "project.identifier", type: "text", label: t("pz-templates:many.project_code"), required: true },
      { key: "project.lead", type: "person", label: t("pz-templates:many.lead"), options: names, labels: people }
    );
  if (usesStart(payload)) columns.push({ key: "start", type: "date", label: t("pz-templates:use.start") });
  for (const v of payload.variables) {
    const field = !error && v.options_from && typeof v.options_from === "object" && byId[v.options_from.field];
    const labels =
      v.type === "person"
        ? people
        : v.type === "yes_no"
          ? new Map([
              ["true", t("common.yes")],
              ["false", t("common.no")],
            ])
          : field && field.type === "dropdown"
            ? new Map(
                field.options
                  .filter((option) => !option.archived)
                  .map((option) => [option.id, label(option.label, currentLocale)])
              )
            : v.options
              ? new Map(v.options.map((option) => [option.key, label(option.name, currentLocale)]))
              : undefined;
    const options = labels
      ? Array.from(labels.values())
      : v.options_from === "priority"
        ? ["urgent", "high", "medium", "low", "none"]
        : undefined;
    columns.push({
      key: "var:" + v.key,
      label: label(v.name, currentLocale),
      type: v.type,
      required: v.required && v.default == null,
      options,
      labels,
    });
  }
  if (isProject) columns.push(projectDetails);
  return columns;
}
