// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "@/projectzero/services/pz-api.service";

/** All times are minutes and all days `2026-12-21`. */
export type TCell = {
  /** The day, or the first day of the week. */
  date: string;
  available: number;
  /** Work that the reader can open, and the work that they cannot, of which they learn nothing else. */
  planned: number;
  other: number;
};

export type TPerson = {
  person: { id: string; display_name: string };
  /** Null for the organization's own hours. */
  hours_per_week: number | null;
  can_set_hours: boolean;
  cells: TCell[];
  undated: number;
  unestimated: number;
};

export type TWorkload = {
  from: string;
  to: string;
  today: string;
  minutes_a_week: number;
  count: number;
  next: number | null;
  people: TPerson[];
};

export type TPlan = { assignee_ids: string[]; start_date: string | null; target_date: string | null };

export type TTask = {
  id: string;
  name: string;
  project_id: string;
  project_identifier: string;
  sequence_id: number;
  start_date: string | null;
  target_date: string | null;
  assignees: string[];
  can_change: boolean;
  estimate: number | null;
  logged: number;
};

export type TCellTasks = { tasks: (TTask & { minutes: number })[]; other: number };
export type TMissing = { tasks: TTask[]; count: number; next: number | null };
export type TChoices = Record<"departments" | "teams" | "projects", { id: string; label: string }[]>;
export type THours = { rows: { starts_on: string; hours_per_week: number | null }[] };
export type TBy = "day" | "week";

class WorkloadService extends PzApiService {
  read = (params: { by: TBy; period: number; place: string; page: number }) =>
    this.call<TWorkload>("get", "/workload/", undefined, { params });
  choices = () => this.call<TChoices>("get", "/workload/places/");
  cell = (personId: string, params: { from: string; to: string }) =>
    this.call<TCellTasks>("get", `/workload/people/${personId}/`, undefined, { params });
  missing = (what: "estimate" | "dates", params: { place: string; page: number }) =>
    this.call<TMissing>("get", `/workload/without-${what}/`, undefined, { params });
  /** Refused when the work item is no longer as `previous` says. */
  change = (issueId: string, plan: TPlan, previous: TPlan) =>
    this.call<TTask>("put", `/workload/items/${issueId}/`, { ...plan, previous });
  hours = (personId: string) => this.call<THours>("get", `/people/${personId}/hours/`);
  setHours = (personId: string, hours: string | null, startsOn: string) =>
    this.call<THours>("put", `/people/${personId}/hours/`, { hours_per_week: hours, starts_on: startsOn });
}

export const workloadService = new WorkloadService();
