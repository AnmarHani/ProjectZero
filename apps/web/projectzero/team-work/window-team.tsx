// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useContext, useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssueModalContext } from "@/components/issues/issue-modal/context";
import type { TTeam } from "./commands";
import { TeamSelect } from "./team-select";
import { teamWork } from "./team-work.service";

export function useWindowTeam() {
  const { t } = useTranslation();
  const [choice, choose] = useState<{ projectId: string; team: TTeam } | null>(null);
  const save: TIssueModalContext["handleCreateUpdatePropertyValues"] = async ({ issueId, projectId, isDraft }) => {
    if (isDraft || choice?.projectId !== projectId) return;
    choose(null);
    try {
      await teamWork.set({ kind: "task", id: issueId }, choice.team.id);
    } catch {
      setTimeout(() => setToast({ type: "error", title: t("pz-team-work:team_not_saved") }));
    }
  };
  return { choice, choose, save };
}
type TWindowTeam = ReturnType<typeof useWindowTeam>;
const WindowTeam = createContext<TWindowTeam | null>(null);
export const WindowTeamProvider = WindowTeam.Provider;

export function ProjectZeroWindowTeam({ projectId, disabled }: { projectId: string; disabled?: boolean }) {
  const state = useContext(WindowTeam);
  if (!state) return null;
  const { choice, choose } = state;
  return (
    <TeamSelect
      chip
      scope={{ project: projectId }}
      disabled={disabled}
      team={choice?.projectId === projectId ? choice.team : null}
      onChange={(team) => choose(team ? { projectId, team } : null)}
    />
  );
}

export function withTeam(fields: Partial<TIssueModalContext>, team: TWindowTeam): Partial<TIssueModalContext> {
  return {
    ...fields,
    handleCreateUpdatePropertyValues: async (args) => {
      await fields.handleCreateUpdatePropertyValues?.(args);
      await team.save(args);
    },
  };
}
