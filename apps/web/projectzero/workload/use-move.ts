// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { isEqual } from "lodash-es";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { store } from "@/lib/store-context";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { refreshTime } from "@/projectzero/time/refresh";
import { planOf } from "./plan";
import { workloadService } from "./workload.service";
import type { TPlan, TTask } from "./workload.service";

/** Gives a work item to other people or other days, with a way back. True when it was done. */
export function useMove() {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);

  const send = async (task: TTask, plan: TPlan, before: TPlan, isBack = false): Promise<boolean> => {
    if (isEqual(plan, before)) return true;
    setBusy(true);
    try {
      const { assignees, ...now } = await workloadService.change(task.id, plan, before);
      store.issue.issues.updateIssue(task.id, {
        assignee_ids: assignees,
        start_date: now.start_date,
        target_date: now.target_date,
      });
      setToast({
        type: "success",
        title: t(`pz-workload:move.${isBack ? "undone" : "done"}`, { name: isolated(task.name) }),
        actionItems: isBack
          ? []
          : [{ label: t("pz-workload:move.undo"), primary: true, onClick: () => void send(task, before, plan, true) }],
      });
      return true;
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
      return false;
    } finally {
      setBusy(false);
      void refreshTime();
    }
  };

  return { busy, move: (task: TTask, plan: TPlan) => send(task, plan, planOf(task)) };
}
