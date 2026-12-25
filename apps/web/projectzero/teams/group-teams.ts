// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TUnit } from "@/projectzero/services/unit.service";

type Group = { department: TUnit["department"]; teams: TUnit[] };

/** Department names may coincide in one language. Keep the groups distinct by ID. */
export function groupTeams(teams: TUnit[], locale: string) {
  const byId = new Map<string, Group>();
  for (const team of teams) {
    const key = team.department?.id ?? "shared";
    const group: Group = byId.get(key) ?? { department: team.department, teams: [] };
    group.teams.push(team);
    byId.set(key, group);
  }
  const collator = new Intl.Collator(locale);
  const groups = [...byId.values()];
  groups.sort((a, b) => {
    if (!a.department || !b.department) return Number(!!a.department) - Number(!!b.department);
    return collator.compare(a.department.name.label, b.department.name.label);
  });
  return groups;
}
