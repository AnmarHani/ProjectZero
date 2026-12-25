// SPDX-License-Identifier: AGPL-3.0-only

import type { TRequestDetail, TRequestPage, TTaskRequest, TWorkTab } from "@/projectzero/components/requests/types";
import { PzApiService } from "./pz-api.service";

export type TPurge = {
  count: number | null;
  asked: { before: string; count: number; by: { id: string; display_name: string }; agreed: boolean } | null;
  may: ("ask" | "agree" | "keep")[];
};

class RequestService extends PzApiService {
  /** What the person asked for, the newest first, 100 at a time. */
  mine = (cursor = "0") => this.call<TRequestPage>("get", `/me/requests/?per_page=100&cursor=${cursor}`);
  /** By its ID or its number. */
  find = (ref: string) => this.call<TRequestDetail>("get", `/requests/${encodeURIComponent(ref)}/`);
  rate = (id: string, score: number, comment: string) =>
    this.call<TRequestDetail>("post", `/requests/${id}/rating/`, { score, comment });
  /** A draft with the same answers. Its ID. */
  askAgain = async (id: string) => (await this.call<{ id: string }>("post", `/requests/${id}/ask-again/`)).id;
  /** An org admin asks by the number, also without being able to open it. */
  askToDelete = (number: string, reason: string) =>
    this.call<void>("post", `/requests/${encodeURIComponent(number)}/ask-to-delete/`, { reason });
  /** The two answers of a manager of the department. */
  deleteForGood = (id: string) => this.call<void>("post", `/requests/${id}/deletion/`);
  keep = (id: string) => this.call<void>("delete", `/requests/${id}/deletion/`);
  /** The closed requests of a department: how many ended before a day, and what a manager asked. */
  purge = (department: string, before: string) =>
    this.call<TPurge>("get", `/departments/${department}/purge/${before ? `?before=${before}` : ""}`);
  askToPurge = (department: string, before: string) =>
    this.call<TPurge>("post", `/departments/${department}/purge/`, { before });
  keepClosed = (department: string) => this.call<void>("delete", `/departments/${department}/purge/`);
  agreeToPurge = (department: string) => this.call<void>("post", `/departments/${department}/purge/agree/`);
  cancel = (id: string) => this.call<unknown>("post", `/requests/${id}/cancel/`);
  /** A task of a project that the request led to. */
  linkTask = (id: string, task: string) => this.call<unknown>("post", `/requests/${id}/link-task/`, { task });
  /** By the ID of the link, also for a task that the person may not open. */
  unlinkTask = (id: string, link: string) => this.call<unknown>("post", `/requests/${id}/unlink-task/`, { link });
  /** The requests that led to a task. */
  ofTask = (issueId: string) => this.call<{ results: TTaskRequest[] }>("get", `/items/${issueId}/requests/`);
  workTabs = () => this.call<{ tabs: TWorkTab[]; sidebar_count: number }>("get", "/me/work-tabs/");
}

export const requestService = new RequestService();
