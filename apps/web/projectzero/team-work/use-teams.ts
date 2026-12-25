// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { store } from "@/lib/store-context";
import { useRefreshRequests } from "@/projectzero/components/requests/detail/use-request";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { takenBy, unassignedFirst } from "./commands";
import type { TCommand, TTarget } from "./commands";
import { teamWork } from "./team-work.service";
import type { TScope } from "./team-work.service";

export function useTeamOptions(scope: TScope | null) {
  const { data: user } = useUser();
  return useSWR(user && scope ? ["pz-team-options", user.id, scope] : null, () => teamWork.options(scope!), {
    shouldRetryOnError: false,
  });
}

export function useTaskTeam(issueId?: string) {
  const { data: user } = useUser();
  return useSWR(user && issueId ? ["pz-task-team", user.id, issueId] : null, () => teamWork.task(issueId!), {
    shouldRetryOnError: false,
  });
}

export function useMyTeams(enabled: boolean) {
  const { data: user } = useUser();
  return useSWR(user && enabled ? ["pz-request-my-teams", user.id] : null, async () => {
    const groups = await teamWork.mine();
    return groups.map((group) => ({ team: group.team, items: unassignedFirst(group.items) }));
  });
}

export function useTeamChange(target: TTarget, number?: string) {
  const { t } = useTranslation();
  const { mutate } = useSWRConfig();
  const refresh = useRefreshRequests();
  const [busy, setBusy] = useState(false);
  async function run(command: TCommand | "set", team: string | null = null) {
    setBusy(true);
    try {
      const state = command === "set" ? await teamWork.set(target, team) : await teamWork.act(target, command);
      if (target.kind === "task" && state) {
        store.issue.issues.updateIssue(target.id, { assignee_ids: state.assignees.map((person) => person.id) });
      }
    } catch (refusal) {
      const error = refusal as TPzError;
      const name = takenBy(error);
      if (name)
        setToast({
          type: "error",
          title: t("pz-team-work:taken", { name: isolated(name) }),
          actionItems: [{ label: t("pz-team-work:join"), primary: true, onClick: () => void run("join") }],
        });
      else setToast({ type: "error", title: error.message || t("pz-team-work:failed") });
    } finally {
      await Promise.allSettled([
        refresh(),
        mutate(
          (key) =>
            Array.isArray(key) && ((key[0] === "pz-task-team" && key[2] === target.id) || key[0] === "pz-assigned")
        ),
      ]);
      setBusy(false);
      if (number)
        setTimeout(() => {
          if (document.activeElement === document.body)
            (
              document.querySelector<HTMLElement>(`[data-request-row="${number}"] a`) ??
              document.querySelector<HTMLElement>("[data-request-list]")
            )?.focus();
        });
    }
  }
  return { busy, run };
}
