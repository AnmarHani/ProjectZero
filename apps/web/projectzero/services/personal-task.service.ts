// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssuePriorities } from "@plane/types";
import { PzApiService } from "./pz-api.service";

export type TChecklistEntry = { text: string; done: boolean };

export type TRepeat = {
  unit: "day" | "week" | "month" | "year";
  every: number;
  /** For weeks: 0 is Monday. Without any, the day of the due date. */
  days?: number[];
};

export type TPersonalTask = {
  id: string;
  title: string;
  notes: string;
  /** `YYYY-MM-DD` */
  due_on: string | null;
  priority: TIssuePriorities;
  checklist: TChecklistEntry[];
  remind_at: string | null;
  /** Goes with a due date: the server adds today when there is none. */
  repeat: TRepeat | null;
  created_at: string;
  done_at: string | null;
};

export type TPersonalTaskChange = Partial<Omit<TPersonalTask, "id" | "created_at" | "done_at">> & { done?: boolean };

const URL = "/me/personal-tasks/";

class PersonalTaskService extends PzApiService {
  list = () => this.call<{ results: TPersonalTask[] }>("get", URL).then(({ results }) => results);
  create = (task: TPersonalTaskChange) => this.call<TPersonalTask>("post", URL, task);
  update = (id: string, change: TPersonalTaskChange) => this.call<TPersonalTask>("patch", `${URL}${id}/`, change);
  remove = (id: string) => this.call<void>("delete", `${URL}${id}/`);
  move = (id: string, projectId: string) =>
    this.call<{ id: string; sequence_id: number }>("post", `${URL}${id}/move/`, { project_id: projectId });
}

export const personalTaskService = new PersonalTaskService();
