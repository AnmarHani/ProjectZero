// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback } from "react";
import useSWR from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { personalTaskService } from "@/projectzero/services/personal-task.service";
import type { TPersonalTask, TPersonalTaskChange } from "@/projectzero/services/personal-task.service";

const changed = (task: TPersonalTask, { done, ...change }: TPersonalTaskChange): TPersonalTask => ({
  ...task,
  ...change,
  ...(done === undefined ? {} : { done_at: done ? new Date().toISOString() : null }),
});

/** The person's own tasks. A change shows at once. When the server refuses it, its own list is loaded again. */
export function usePersonalTasks() {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  // The ID keeps the tasks apart when another person signs in without loading the page again.
  const key = currentUser ? ["pz-personal-tasks", currentUser.id] : null;
  const { data: tasks, error, mutate } = useSWR(key, personalTaskService.list);

  const show = useCallback(
    (update: (tasks: TPersonalTask[]) => TPersonalTask[]) =>
      mutate((current) => update(current ?? []), { revalidate: false }),
    [mutate]
  );

  /** Says whether the server accepted it. */
  const send = useCallback(
    async (request: Promise<unknown>): Promise<boolean> => {
      try {
        await request;
        return true;
      } catch {
        setToast({ type: "error", title: t("pz-personal:not_saved"), message: t("pz-personal:try_again") });
        void mutate();
        return false;
      }
    },
    [mutate, t]
  );

  const add = useCallback(
    (task: TPersonalTaskChange) =>
      send(personalTaskService.create(task).then((created) => show((current) => [...current, created]))),
    [send, show]
  );

  const change = useCallback(
    (id: string, values: TPersonalTaskChange) => {
      void show((current) => current.map((task) => (task.id === id ? changed(task, values) : task)));
      return send(
        personalTaskService.update(id, values).then(({ due_on, repeat }) => {
          // The tick adds the next task of one that repeats, or takes it back.
          if (repeat && values.done !== undefined) return mutate();
          if (values.due_on === undefined && values.repeat === undefined) return undefined;
          // The server keeps the date and the repeat together.
          return show((current) => current.map((task) => (task.id === id ? { ...task, due_on, repeat } : task)));
        })
      );
    },
    [mutate, send, show]
  );

  const remove = useCallback(
    (id: string) => {
      void show((current) => current.filter((task) => task.id !== id));
      return send(personalTaskService.remove(id));
    },
    [send, show]
  );

  /** Take it off the list. It has become a work item. */
  const forget = useCallback((id: string) => void show((current) => current.filter((task) => task.id !== id)), [show]);

  return { tasks, error, retry: () => mutate(), add, change, remove, forget };
}
