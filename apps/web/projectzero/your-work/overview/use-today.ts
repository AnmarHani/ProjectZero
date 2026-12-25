// SPDX-License-Identifier: AGPL-3.0-only

import { useProjectState } from "@/hooks/store/use-project-state";
import { usePersonalTasks } from "@/projectzero/components/personal-tasks/use-personal-tasks";
import { useDay } from "../use-day";
import { OPEN_STATE_GROUPS, useAssigned } from "./use-assigned";

/** How much is due today and was due before, of the work items and the personal tasks together. Undefined while it
 * loads, null when a list could not be loaded. To be used in an observer. */
export function useToday() {
  const { issues, hasFailed } = useAssigned();
  const { tasks, error } = usePersonalTasks();
  const { getStateById } = useProjectState();
  const today = useDay();
  if (hasFailed || (!tasks && error)) return null;
  if (!issues || !tasks) return undefined;

  const isOpen = (stateId?: string | null) => {
    const group = getStateById(stateId)?.group;
    return !group || OPEN_STATE_GROUPS.includes(group);
  };
  const items = issues.filter((issue) => isOpen(issue.state_id)).map((issue) => issue.target_date);
  const personal = tasks.filter((task) => !task.done_at).map((task) => task.due_on);
  return {
    due: [...items, ...personal].filter((day) => day === today).length,
    personal: personal.filter((day) => day === today).length,
    overdue: [...items, ...personal].filter((day) => day && day < today).length,
  };
}
