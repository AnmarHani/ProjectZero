// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { GroupOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TSupportedOperators, TWorkItemFilterProperty } from "@plane/types";
import { COLLECTION_OPERATOR, EQUALITY_OPERATOR } from "@plane/types";
import { createFilterConfig, createOperatorConfigEntry, getMultiSelectConfig } from "@plane/utils";
import { useAudienceOptions } from "@/projectzero/components/audience-entry";
import { useAccess } from "@/projectzero/store/use-access";
import type { TTeam } from "./commands";
import { useTeamOptions } from "./use-teams";

/** Project editors can also see teams with a role here even when they don't belong to those teams. */
export function useVisibleTeams(projectId?: string) {
  const { can } = useAccess();
  const { data: choices } = useAudienceOptions();
  const { data: projectTeams } = useTeamOptions(
    projectId && can("project.items.write", { project: projectId }) ? { project: projectId } : null
  );
  return useMemo(() => {
    const visible = new Map<string, TTeam>();
    for (const entry of choices ?? []) if (entry.kind === "team") visible.set(entry.id, entry);
    for (const team of projectTeams ?? []) visible.set(team.id, team);
    const sorted = Array.from(visible.values());
    sorted.sort((a, b) => a.label.localeCompare(b.label));
    return sorted;
  }, [projectTeams, choices]);
}

export function useTeamFilter(projectId: string | undefined, allowedOperators: Set<TSupportedOperators>) {
  const teams = useVisibleTeams(projectId);
  const { t } = useTranslation();
  const label = t("pz-team-work:team");
  return useMemo(
    () =>
      createFilterConfig<TWorkItemFilterProperty>({
        id: "team" as TWorkItemFilterProperty,
        label,
        icon: GroupOutline,
        isEnabled: !!teams.length,
        supportedOperatorConfigsMap: new Map([
          createOperatorConfigEntry(
            COLLECTION_OPERATOR.IN,
            { label, allowedOperators, isEnabled: !!teams.length },
            (updatedParams) =>
              getMultiSelectConfig<TTeam, string, string>(
                {
                  items: teams,
                  getId: (team) => team.id,
                  getValue: (team) => team.id,
                  getLabel: (team) => team.label,
                  getIconData: () => "",
                },
                { singleValueOperator: EQUALITY_OPERATOR.EXACT, ...updatedParams },
                {}
              )
          ),
        ]),
      }),
    [label, teams, allowedOperators]
  );
}
