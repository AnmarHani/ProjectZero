// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";

export type TFailedJob = {
  id: string;
  /** In the reader's language, like `explanation`. */
  kind_label: string;
  failed_at: string;
  /** Null for a reminder, as is `explanation`: they would tell something about a personal task. */
  attempts: number | null;
  explanation: string | null;
  can_retry: boolean;
};

export type TJobsSummary = {
  failed: number;
  oldest_failed_at: string | null;
  failing_repeatedly: boolean;
  /** Set while nothing works on the jobs at all. */
  waiting_since: string | null;
};

type TRun = { finished_at: string; ok: boolean; age_hours: number };
export type TBackups = {
  last_backup: TRun | null;
  last_restore_test: TRun | null;
  target_set: boolean;
  /** Whether the copy off the server is encrypted, if there is one. */
  encrypted: boolean;
  /** The most urgent one. "stale" also when no backup was ever made. */
  warning: "failed" | "stale" | "no_target" | null;
};

class JobsService extends PzApiService {
  failed = () => this.call<{ results: TFailedJob[]; total: number }>("get", "/jobs/failed/");
  retry = (id: string) => this.call<{ queued: number }>("post", `/jobs/failed/${id}/retry/`);
  summary = () => this.call<TJobsSummary>("get", "/jobs/summary/");
  backups = () => this.call<TBackups>("get", "/backups/");
}

export const jobsService = new JobsService();
