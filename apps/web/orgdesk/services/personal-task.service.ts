// SPDX-License-Identifier: AGPL-3.0-only

import type { TIssuePriorities } from "@plane/types";
import { OdApiService } from "./od-api.service";

export type TChecklistEntry = { text: string; done: boolean };

export type TPersonalTask = {
  id: string;
  title: string;
  notes: string;
  /** `YYYY-MM-DD` */
  due_on: string | null;
  priority: TIssuePriorities;
  checklist: TChecklistEntry[];
  created_at: string;
  done_at: string | null;
};

export type TPersonalTaskChange = Partial<Omit<TPersonalTask, "id" | "created_at" | "done_at">> & { done?: boolean };

const URL = "/me/personal-tasks/";

class PersonalTaskService extends OdApiService {
  list = () => this.call<{ results: TPersonalTask[] }>("get", URL).then(({ results }) => results);
  create = (task: TPersonalTaskChange) => this.call<TPersonalTask>("post", URL, task);
  update = (id: string, change: TPersonalTaskChange) => this.call<TPersonalTask>("patch", `${URL}${id}/`, change);
  remove = (id: string) => this.call<void>("delete", `${URL}${id}/`);
}

export const personalTaskService = new PersonalTaskService();
